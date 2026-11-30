"""Coordinate streaming extraction, validation, deduplication and metrics."""

import logging
from collections.abc import Callable, Sequence
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4

from .config import Settings
from .contracts import (
    Clock,
    DuplicatePolicy,
    ErrorCode,
    FileIssue,
    ProcessingResult,
    RecordError,
    RejectedRecord,
    Sale,
    Status,
    ValidationMode,
)
from .csv_reader import read_rows
from .metrics import Aggregator
from .observability import measure
from .validation import safe_id, validate_row


@dataclass(frozen=True)
class Report:
    metadata: dict[str, object]
    processing: dict[str, object]
    metrics: dict[str, object]
    groupings: dict[str, object]
    rankings: dict[str, object]


@dataclass(frozen=True)
class Run:
    result: ProcessingResult
    report: Report
    rejects: tuple[RejectedRecord, ...]


def _clock() -> datetime:
    return datetime.now(UTC)


def _new_id() -> str:
    return str(uuid4())


def process(
    files: Sequence[Path],
    root: Path,
    settings: Settings,
    logger: logging.Logger,
    *,
    clock: Clock = _clock,
    id_factory: Callable[[], str] = _new_id,
    counter: Callable[[], float] = perf_counter,
) -> Run:
    """Process files by name, stopping early only in strict mode."""
    ordered = sorted(files)
    started = clock()
    result = ProcessingResult(
        id_factory(),
        started,
        tuple(path.relative_to(root).as_posix() for path in ordered),
    )
    strict = settings.processing.validation_mode is ValidationMode.STRICT
    duplicate_error = settings.processing.duplicate_policy is DuplicatePolicy.ERROR
    agg = Aggregator(
        settings.processing.reporting_timezone, settings.processing.ranking_limit
    )
    seen: dict[str, Sale] = {}
    rejects: list[RejectedRecord] = []

    def event(level: int, name: str, message: str, **context: object) -> None:
        logging.LoggerAdapter(
            logger, {"event": name, "execution_id": result.execution_id, **context}
        ).log(level, message)

    event(logging.INFO, "pipeline_started", "Sales pipeline started")
    with measure(counter) as timing:
        for path, name in zip(ordered, result.source_files, strict=True):
            event(logging.DEBUG, "file_started", "Reading CSV", source_file=name)
            with measure(counter) as file_timing:
                try:
                    has_records = False
                    with closing(read_rows(path, settings.input)) as rows:
                        for row in rows:
                            has_records = True
                            try:
                                sale = validate_row(
                                    row, settings.processing.allowed_currencies
                                )
                            except RecordError as error:
                                result.rejected_records += 1
                                result.warnings += int(not strict)
                                rejects.append(
                                    RejectedRecord(
                                        name,
                                        row.record_number,
                                        row.line_number,
                                        safe_id(row.fields.get("sale_id", "")),
                                        error.code,
                                        str(error),
                                    )
                                )
                                event(
                                    logging.ERROR if strict else logging.WARNING,
                                    "record_rejected",
                                    str(error),
                                    source_file=name,
                                    record_number=row.record_number,
                                    error_code=error.code,
                                )
                                if strict:
                                    result.status = Status.FAILED
                                    break
                                continue

                            if (first := seen.get(sale.sale_id)) is not None:
                                result.duplicate_records += 1
                                result.warnings += int(not duplicate_error)
                                code = (
                                    ErrorCode.DUPLICATE
                                    if first == sale
                                    else ErrorCode.CONFLICT
                                )
                                level = (
                                    logging.ERROR
                                    if duplicate_error
                                    else logging.WARNING
                                )
                                event(
                                    level,
                                    "duplicate_record",
                                    "Duplicate sale ID",
                                    source_file=name,
                                    record_number=row.record_number,
                                    error_code=code,
                                )
                                if strict and duplicate_error:
                                    result.status = Status.FAILED
                                    break
                                continue
                            seen[sale.sale_id] = sale
                            agg.add(sale)
                            result.accepted_records += 1
                    if not has_records:
                        result.warnings += 1
                        event(
                            logging.WARNING,
                            "file_has_no_records",
                            "CSV contains only headers",
                            source_file=name,
                        )
                except RecordError as error:
                    result.file_errors.append(FileIssue(name, error.code, str(error)))
                    event(
                        logging.ERROR,
                        "file_error",
                        str(error),
                        source_file=name,
                        error_code=error.code,
                    )
                    if strict:
                        result.status = Status.FAILED
            event(
                logging.INFO,
                "file_finished",
                "CSV processing finished",
                source_file=name,
                duration_ms=round(file_timing.duration_seconds * 1000, 3),
            )
            if result.status is Status.FAILED:
                break

    if result.status is not Status.FAILED and (
        result.rejected_records
        or result.file_errors
        or (duplicate_error and result.duplicate_records)
    ):
        result.status = (
            Status.PARTIAL_SUCCESS if result.accepted_records else Status.FAILED
        )
    finished = clock()
    result.finished_at = finished
    result.duration_seconds = timing.duration_seconds
    event(
        logging.INFO,
        "pipeline_finished",
        "Sales pipeline finished",
        duration_ms=round(timing.duration_seconds * 1000, 3),
        accepted_records=result.accepted_records,
        rejected_records=result.rejected_records,
    )
    report = Report(
        {
            "execution_id": result.execution_id,
            "generated_at": finished,
            "reporting_timezone": settings.processing.reporting_timezone,
            "schema_version": "1.0",
        },
        {
            **asdict(result),
            "total_records": result.total_records,
        },
        agg.build(),
        agg.groupings(),
        agg.rankings(),
    )
    return Run(result, report, tuple(rejects))
