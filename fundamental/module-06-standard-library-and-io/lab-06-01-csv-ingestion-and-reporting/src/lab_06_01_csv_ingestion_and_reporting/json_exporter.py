"""Serialize explicit report types and publish each output atomically."""

import json
import os
from dataclasses import asdict, is_dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast


class ReportEncoder(json.JSONEncoder):
    """Encode report data without silently stringifying unsupported objects."""

    def default(self, o: object) -> object:
        value = o
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError("Non-finite monetary value.")
            return format(value, "f")
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        if isinstance(value, Enum):
            return cast(object, value.value)
        if isinstance(value, Path):
            return str(value)
        if is_dataclass(value) and not isinstance(value, type):
            return asdict(value)
        if isinstance(value, (set, frozenset)):
            return sorted(value)
        return cast(object, super().default(value))


def publish_json(entries: dict[Path, object], *, overwrite: bool, pretty: bool) -> None:
    """Stage every report first, then publish atomically per file."""
    staged: dict[Path, Path] = {}
    try:
        for path, data in entries.items():
            if not overwrite and path.exists():
                raise FileExistsError(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, delete=False
            ) as stream:
                staged[path] = Path(stream.name)
                json.dump(
                    data,
                    stream,
                    cls=ReportEncoder,
                    ensure_ascii=False,
                    allow_nan=False,
                    indent=2 if pretty else None,
                    sort_keys=True,
                )
                stream.write("\n")
        for target, temporary in staged.items():
            if overwrite:
                os.replace(temporary, target)
            else:
                os.link(temporary, target)
    finally:
        for temporary in staged.values():
            temporary.unlink(missing_ok=True)
