import json
import logging
import runpy
import sys
from contextlib import redirect_stderr
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest

from lab_06_01_csv_ingestion_and_reporting.automation import run_pipeline
from lab_06_01_csv_ingestion_and_reporting.config import LogSettings
from lab_06_01_csv_ingestion_and_reporting.main import main
from lab_06_01_csv_ingestion_and_reporting.observability import (
    JsonFormatter,
    configure_logging,
    measure,
)

PACKAGE = "lab_06_01_csv_ingestion_and_reporting"


def select(root: Path, pattern: str) -> None:
    (root / "config.json").write_text(json.dumps({"input": {"pattern": pattern}}))


def test_cli_reports_and_protects_previous_output(workspace: Path) -> None:
    select(workspace, "sales_valid.csv")
    args = ["--root", str(workspace), "--config", "config.json"]
    assert main(args) == 0
    path = workspace / "output/sales_report.json"
    baseline = path.read_bytes()
    report = json.loads(baseline)
    assert report["metrics"]["totals_by_currency"]["MXN"]["net_amount"] == "800.00"
    rejected = json.loads((workspace / "output/rejected_records.json").read_text())
    assert rejected == {
        "execution_id": report["metadata"]["execution_id"],
        "records": [],
    }
    assert main(args) == 1
    assert path.read_bytes() == baseline
    assert main([*args, "--overwrite"]) == 0


def test_cli_strict_abort_and_lenient_partial(workspace: Path) -> None:
    select(workspace, "sales_invalid.csv")
    args = ["--root", str(workspace), "--config", "config.json"]
    assert main([*args, "--mode", "strict"]) == 1
    assert not (workspace / "output").exists()
    assert main(args) == 0
    report = json.loads((workspace / "output/sales_report.json").read_text())
    assert report["processing"]["status"] == "PARTIAL_SUCCESS"


def test_cli_rejects_replacing_config(workspace: Path) -> None:
    original = workspace / "config.json"
    original.write_text(
        json.dumps(
            {
                "input": {"pattern": "sales_valid.csv"},
                "output": {"directory": ".", "report_filename": "config.json"},
            }
        )
    )
    before = original.read_bytes()
    assert (
        main(["--root", str(workspace), "--config", "config.json", "--overwrite"]) == 1
    )
    assert original.read_bytes() == before


def test_cli_initialization_and_no_matching_files(
    workspace: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--root", str(workspace), "--config", "missing.json"]) == 1
    assert "Could not read configuration" in capsys.readouterr().err
    select(workspace, "not-found.csv")
    assert main(["--root", str(workspace), "--config", "config.json"]) == 1
    assert "No CSV input files matched" in capsys.readouterr().err


def test_cli_keyboard_interrupt(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(f"{PACKAGE}.main.discover", Mock(side_effect=KeyboardInterrupt))
    assert main(["--root", str(workspace)]) == 130


def test_module_entry_and_subprocess(
    workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    select(workspace, "sales_valid.csv")
    arguments = ["--config", "config.json"]
    monkeypatch.setattr(sys, "argv", [PACKAGE, "--root", str(workspace), *arguments])
    with pytest.raises(SystemExit) as exit_status:
        runpy.run_module(PACKAGE, run_name="__main__")
    assert exit_status.value.code == 0
    child = run_pipeline(workspace, [*arguments, "--overwrite"])
    assert child.returncode == 0 and "SUCCESS:" in child.stdout
    events = [json.loads(line) for line in child.stderr.splitlines()]
    assert len({event["execution_id"] for event in events}) == 1


def test_rotating_logs_and_text_console(workspace: Path) -> None:
    stream = StringIO()
    with redirect_stderr(stream):
        logger = configure_logging(
            LogSettings(level="DEBUG", console_level="INFO", format="text"), workspace
        )
        logger.debug("Filtered detail")
        logger.info("Testing console")
    assert "INFO" in stream.getvalue() and "Filtered detail" not in stream.getvalue()
    logger = configure_logging(
        LogSettings(
            console_enabled=False, file_enabled=True, max_bytes=250, backup_count=2
        ),
        workspace,
    )
    for index in range(6):
        logger.info(
            "Event %s", index, extra={"event": "probe", "execution_id": "EXEC-1"}
        )
    target = workspace / "logs/application.log"
    assert target.with_suffix(".log.1").is_file()
    assert json.loads(target.read_text().strip())["execution_id"] == "EXEC-1"
    configure_logging(LogSettings(console_enabled=False), workspace)


def test_exception_formatter_and_monotonic_timing() -> None:
    clock = iter([10.0, 10.5])
    with pytest.raises(RuntimeError), measure(clock.__next__) as timing:
        raise RuntimeError("example")
    assert timing.duration_seconds == 0.5
    record = logging.makeLogRecord(
        {
            "name": "sales_report",
            "levelname": "CRITICAL",
            "msg": "Failed",
            "created": datetime(2026, 1, 1, tzinfo=UTC).timestamp(),
            "exc_info": (RuntimeError, RuntimeError("example"), None),
            "private_data": "do not include",
        }
    )
    event = json.loads(JsonFormatter().format(record))
    assert event["level"] == "CRITICAL"
    assert "RuntimeError: example" in event["exception"]
    assert "private_data" not in event


def test_workspace_file_and_logging_initialization_error(
    workspace: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    select(workspace, "sales_valid.csv")
    assert main(["--root", str(workspace / "config.json")]) == 1
    monkeypatch.setattr(
        f"{PACKAGE}.observability.dictConfig", Mock(side_effect=ValueError)
    )
    assert main(["--root", str(workspace)]) == 1


def test_logging_cannot_append_to_hardlinked_input(workspace: Path) -> None:
    import os

    select(workspace, "sales_valid.csv")
    source = workspace / "data/input/sales_valid.csv"
    baseline = source.read_bytes()
    path = workspace / "logging.json"
    path.write_text('{"file_enabled": true}')
    (workspace / "logs").mkdir()
    os.link(source, workspace / "logs/application.log")
    assert main(["--root", str(workspace), "--logging-config", "logging.json"]) == 1
    assert source.read_bytes() == baseline
