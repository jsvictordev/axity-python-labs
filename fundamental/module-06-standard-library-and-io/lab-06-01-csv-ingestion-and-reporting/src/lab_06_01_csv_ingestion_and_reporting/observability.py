"""Configured text or JSON logging and a monotonic timing context."""

import json
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from logging.config import dictConfig
from pathlib import Path
from time import perf_counter

from .config import LogSettings
from .contracts import SalesError
from .paths import output_path

LOGGER_NAME = "sales_report"


class JsonFormatter(logging.Formatter):
    """Encode only named, operational fields on a single line."""

    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in (
            "event",
            "execution_id",
            "source_file",
            "record_number",
            "error_code",
            "duration_ms",
            "accepted_records",
            "rejected_records",
        ):
            if hasattr(record, key):
                data[key] = getattr(record, key)
        if record.exc_info:
            data["exception"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False, allow_nan=False)


def configure_logging(settings: LogSettings, root: Path) -> logging.Logger:
    """Build trusted dictConfig entries from validated scalar settings."""
    handlers: dict[str, dict[str, object]] = {}
    if settings.console_enabled:
        handlers["console"] = {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stderr",
        }
    if settings.file_enabled:
        path = output_path(root, settings.directory, settings.filename, ".log")
        if path.exists() and path.stat().st_nlink > 1:
            raise SalesError("Log file must not have hard links.")
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers["file"] = {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(path),
            "encoding": "utf-8",
            "maxBytes": settings.max_bytes,
            "backupCount": settings.backup_count,
        }
    for name, handler in handlers.items():
        level = settings.console_level if name == "console" else settings.file_level
        handler.update(
            level=settings.level if level == "inherit" else level,
            formatter=settings.format,
            filters=["sales"],
        )
    try:
        dictConfig(
            {
                "version": 1,
                "disable_existing_loggers": False,
                "formatters": {
                    "json": {"()": JsonFormatter},
                    "text": {
                        "format": "%(asctime)s %(levelname)s %(name)s %(message)s"
                    },
                },
                "handlers": handlers,
                "filters": {"sales": {"name": LOGGER_NAME}},
                "loggers": {
                    LOGGER_NAME: {
                        "level": settings.level,
                        "handlers": list(handlers),
                        "propagate": False,
                    }
                },
            }
        )
    except ValueError as error:
        raise SalesError("Could not initialize logging.") from error
    return logging.getLogger(LOGGER_NAME)


@dataclass
class Timing:
    duration_seconds: float = 0.0


@contextmanager
def measure(counter: Callable[[], float] = perf_counter) -> Iterator[Timing]:
    """Record elapsed monotonic time even when the operation raises."""
    start = counter()
    timing = Timing()
    try:
        yield timing
    finally:
        timing.duration_seconds = counter() - start
