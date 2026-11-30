"""JSON operational events with an explicit allowlist."""

import json
import logging
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TypedDict


class Event(TypedDict, total=False):
    event: str
    execution_id: str
    attempt: int
    delay_seconds: float
    bytes_written: int
    duration_seconds: float
    http_version: str
    error: str


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in (
            "event",
            "execution_id",
            "attempt",
            "delay_seconds",
            "http_version",
            "bytes_written",
            "duration_seconds",
            "error",
            "method",
            "status",
            "metrics",
        ):
            if hasattr(record, key):
                fields[key] = getattr(record, key)
        return json.dumps(fields, ensure_ascii=False, allow_nan=False)


def configure_logging(level: str, log_file: Path | None) -> logging.Logger:
    """Configure the application logger with JSON console and optional rotation."""
    logger = logging.getLogger("http_client")
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        if log_file.is_symlink() or (
            log_file.exists() and log_file.stat().st_nlink > 1
        ):
            raise OSError("Log destination is linked to another file.")
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                log_file, maxBytes=1_048_576, backupCount=3, encoding="utf-8"
            )
        )
    for previous in logger.handlers[:]:
        logger.removeHandler(previous)
        previous.close()
    for handler in handlers:
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
