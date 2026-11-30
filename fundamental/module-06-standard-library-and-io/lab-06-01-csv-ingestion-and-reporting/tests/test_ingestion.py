import csv
import logging
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from lab_06_01_csv_ingestion_and_reporting.config import InputSettings, Settings
from lab_06_01_csv_ingestion_and_reporting.contracts import (
    DuplicatePolicy,
    ErrorCode,
    RecordError,
    Status,
    ValidationMode,
)
from lab_06_01_csv_ingestion_and_reporting.csv_reader import COLUMNS, read_rows
from lab_06_01_csv_ingestion_and_reporting.pipeline import Run, process
from lab_06_01_csv_ingestion_and_reporting.validation import to_utc, validate_row

STAMP = datetime(2026, 1, 16, tzinfo=UTC)


def execute(
    root: Path, names: tuple[str, ...], settings: Settings | None = None
) -> Run:
    return process(
        [root / "data" / "input" / name for name in names],
        root,
        settings or Settings(),
        logging.getLogger("test.pipeline"),
        clock=lambda: STAMP,
        id_factory=lambda: "EXEC-001",
    )


def test_reference(workspace: Path) -> None:
    run = execute(workspace, ("sales_valid.csv",))
    assert run.result.status is Status.SUCCESS
    assert (run.result.total_records, run.result.accepted_records) == (3, 3)
    assert run.result.rejected_records == run.result.duplicate_records == 0
    assert run.report.metadata["execution_id"] == "EXEC-001"
    metrics = run.report.metrics
    assert [
        metrics[k]
        for k in ("unique_orders", "unique_products", "unique_stores", "total_units")
    ] == [3, 3, 2, 6]
    currencies = metrics["totals_by_currency"]
    assert isinstance(currencies, dict)
    mxn = currencies["MXN"]
    assert [
        str(mxn[k])
        for k in (
            "gross_amount",
            "discount_amount",
            "net_amount",
            "average_order_value",
            "minimum_record_value",
            "maximum_record_value",
        )
    ] == [
        "850.00",
        "50.00",
        "800.00",
        "266.67",
        "50.00",
        "570.00",
    ]
    ranks = run.report.rankings
    assert ranks["products_by_units"] == [
        {"key": "PROD-003", "value": 3},
        {"key": "PROD-001", "value": 2},
        {"key": "PROD-002", "value": 1},
    ]
    line = validate_row(
        next(read_rows(workspace / "data/input/sales_valid.csv", InputSettings())),
        ("MXN",),
    )
    assert (line.gross_amount, line.discount_amount, line.net_amount) == (
        Decimal("200.00"),
        Decimal("20.00"),
        Decimal("180.00"),
    )


def test_multicurrency_and_local_date(workspace: Path) -> None:
    report = execute(workspace, ("sales_multiple_timezones.csv",)).report
    currencies = report.metrics["totals_by_currency"]
    assert isinstance(currencies, dict) and set(currencies) == {"MXN", "USD", "EUR"}
    assert currencies["USD"]["net_amount"] == Decimal("50.00")
    groups = report.groupings["day"]
    assert isinstance(groups, dict) and set(groups) == {"2026-01-14", "2026-01-15"}
    assert set(groups["2026-01-14"]) == {"MXN"}


def test_duplicate_policy_and_sorted_files(
    workspace: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    base = Settings()
    names = ("sales_valid.csv", "sales_duplicates.csv")
    run = execute(workspace, names)
    assert run.result.status is Status.SUCCESS
    assert (run.result.total_records, run.result.duplicate_records) == (6, 3)
    assert run.result.source_files[0].endswith("sales_duplicates.csv")
    assert any(
        getattr(record, "error_code", None) == ErrorCode.CONFLICT
        for record in caplog.records
    )
    assert any(record.levelno == logging.DEBUG for record in caplog.records)
    policy = replace(base.processing, duplicate_policy=DuplicatePolicy.ERROR)
    partial = execute(workspace, names, replace(base, processing=policy))
    assert (
        partial.result.status is Status.PARTIAL_SUCCESS
        and partial.result.duplicate_records == 3
    )
    strict = replace(policy, validation_mode=ValidationMode.STRICT)
    aborted = execute(workspace, names, replace(base, processing=strict))
    assert aborted.result.status is Status.FAILED and aborted.result.total_records == 2
    allowed = replace(base.processing, validation_mode=ValidationMode.STRICT)
    assert (
        execute(workspace, names, replace(base, processing=allowed)).result.status
        is Status.SUCCESS
    )


def test_partial_and_strict_file_and_record_failures(workspace: Path) -> None:
    base = Settings()
    strict = replace(
        base, processing=replace(base.processing, validation_mode=ValidationMode.STRICT)
    )
    names = ("sales_invalid.csv", "sales_empty.csv", "missing.csv")
    run = execute(workspace, names)
    assert run.result.status is Status.PARTIAL_SUCCESS
    assert (
        run.result.accepted_records,
        run.result.rejected_records,
        len(run.result.file_errors),
    ) == (1, 2, 2)
    assert [item.error_code for item in run.rejects] == [
        ErrorCode.QUANTITY,
        ErrorCode.CURRENCY,
    ]
    assert run.rejects[0].line_number == 3
    assert execute(workspace, names, strict).result.total_records == 0
    stopped = execute(workspace, ("sales_invalid.csv",), strict)
    assert stopped.result.status is Status.FAILED and stopped.result.total_records == 2
    assert execute(workspace, ("missing.csv",)).result.status is Status.FAILED


def test_header_only_is_not_a_file_error(workspace: Path) -> None:
    path = workspace / "data/input/header.csv"
    path.write_text(",".join(COLUMNS) + "\n")
    run = execute(workspace, ("header.csv",))
    assert run.result.status is Status.SUCCESS
    assert run.result.total_records == 0 and run.result.warnings == 1


@pytest.mark.parametrize(
    "header",
    [
        "",
        "foo",
        ",".join((*COLUMNS, "sale_id")),
        ",".join((*COLUMNS, "")),
        ",".join((*COLUMNS, "extra")),
    ],
)
def test_bad_headers(tmp_path: Path, header: str) -> None:
    path = tmp_path / "input.csv"
    path.write_text(header)
    with pytest.raises(RecordError) as error:
        next(read_rows(path, InputSettings()))
    assert error.value.code is ErrorCode.HEADER


def test_bom_dialect_multiline_and_width(tmp_path: Path, workspace: Path) -> None:
    original = workspace / "data/input/sales_valid.csv"
    with original.open(newline="") as stream:
        row = next(csv.DictReader(stream))
    row["product_name"] = "Mouse, edition\nnew"
    target = tmp_path / "dialect.csv"
    with target.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=[*COLUMNS, "extra"], delimiter=";")
        writer.writeheader()
        writer.writerow(row)
        raw = csv.writer(stream, delimiter=";")
        raw.writerow(["SHORT"])
        raw.writerow(["LONG"] * 16)
    with target.open(encoding="utf-8-sig", newline="") as stream:
        assert next(csv.reader(stream, delimiter=";"))[0] == "sale_id"
    first, short, long = read_rows(
        target, InputSettings(delimiter=";", allow_extra_columns=True)
    )
    assert (first.record_number, first.line_number) == (1, 3)
    assert validate_row(first, ("MXN",)).product_name == row["product_name"]
    for candidate in (short, long):
        with pytest.raises(RecordError) as caught:
            validate_row(candidate, ("MXN",))
        assert caught.value.code is ErrorCode.COLUMN_COUNT


@pytest.mark.parametrize(
    ("key", "value", "code"),
    [
        ("sale_id", "?", ErrorCode.IDENTIFIER),
        ("store_name", " ", ErrorCode.TEXT),
        ("quantity", "0", ErrorCode.QUANTITY),
        ("quantity", "1.1", ErrorCode.QUANTITY),
        ("unit_price", "NaN", ErrorCode.AMOUNT),
        ("unit_price", "Infinity", ErrorCode.AMOUNT),
        ("unit_price", "-1", ErrorCode.AMOUNT),
        ("unit_price", "bad", ErrorCode.AMOUNT),
        ("unit_price", "1e12", ErrorCode.AMOUNT),
        ("discount_rate", "1.1", ErrorCode.AMOUNT),
        ("payment_method", "WIRE", ErrorCode.PAYMENT),
    ],
)
def test_invalid_field(workspace: Path, key: str, value: str, code: ErrorCode) -> None:
    row = next(read_rows(workspace / "data/input/sales_valid.csv", InputSettings()))
    row.fields[key] = value
    with pytest.raises(RecordError) as error:
        validate_row(row, ("MXN",))
    assert error.value.code is code


@pytest.mark.parametrize(
    ("value", "zone", "utc"),
    [
        ("2026-11-01T01:30:00-04:00", "America/New_York", "2026-11-01T05:30:00+00:00"),
        ("2026-11-01T01:30:00-05:00", "America/New_York", "2026-11-01T06:30:00+00:00"),
        ("2026-01-15T12:00:00", "America/Los_Angeles", "2026-01-15T20:00:00+00:00"),
    ],
)
def test_utc(value: str, zone: str, utc: str) -> None:
    assert to_utc(value, zone).isoformat() == utc


@pytest.mark.parametrize(
    ("value", "zone", "code"),
    [
        ("2026-11-01T01:30:00", "America/New_York", ErrorCode.DATE),
        ("2026-03-08T02:30:00", "America/New_York", ErrorCode.DATE),
        ("2026-01-01T12:00:00-04:00", "America/New_York", ErrorCode.DATE),
        ("2026-01-01", "UTC", ErrorCode.DATE),
        ("2026-02-29T12:00:00", "UTC", ErrorCode.DATE),
        ("2026-01-01T12:00:00", "Mars/Olympus", ErrorCode.TIMEZONE),
    ],
)
def test_rejected_timestamps(value: str, zone: str, code: ErrorCode) -> None:
    with pytest.raises(RecordError) as error:
        to_utc(value, zone)
    assert error.value.code is code


def test_parse_failure_after_valid_record(workspace: Path) -> None:
    path = workspace / "data/input/broken.csv"
    source = workspace / "data/input/sales_valid.csv"
    header, first, *_ = source.read_text().splitlines()
    path.write_text(f'{header}\n{first}\n"unclosed\n')
    run = execute(workspace, ("broken.csv",))
    assert run.result.status is Status.PARTIAL_SUCCESS
    assert run.result.total_records == 1
    assert run.result.file_errors[0].error_code is ErrorCode.FILE


def test_expected_report_snapshot(workspace: Path) -> None:
    import json

    from lab_06_01_csv_ingestion_and_reporting.json_exporter import ReportEncoder

    counter = iter([0.0, 0.0, 0.25, 0.5])
    run = process(
        [workspace / "data/input/sales_valid.csv"],
        workspace,
        Settings(),
        logging.getLogger("snapshot"),
        clock=lambda: STAMP,
        id_factory=lambda: "EXEC-001",
        counter=counter.__next__,
    )
    expected = (
        Path(__file__).resolve().parents[1] / "data/expected/expected_report.json"
    )
    assert json.loads(json.dumps(run.report, cls=ReportEncoder)) == json.loads(
        expected.read_text()
    )


def test_default_identity_and_aware_clock(workspace: Path) -> None:
    from uuid import UUID

    run = process([], workspace, Settings(), logging.getLogger("default"))
    assert UUID(run.result.execution_id).version == 4
    assert run.result.started_at.tzinfo is UTC
    assert run.result.finished_at is not None and run.result.finished_at.tzinfo is UTC
