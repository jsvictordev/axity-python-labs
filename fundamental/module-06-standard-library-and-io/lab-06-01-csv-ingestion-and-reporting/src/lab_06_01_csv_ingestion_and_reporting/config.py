"""Safely load, merge, and validate YAML or JSON settings."""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode

from .contracts import DuplicatePolicy, SalesError, ValidationMode


@dataclass(frozen=True)
class InputSettings:
    directory: str = "data/input"
    pattern: str = "*.csv"
    recursive: bool = False
    encoding: str = "utf-8-sig"
    delimiter: str = ","
    allow_extra_columns: bool = False


@dataclass(frozen=True)
class OutputSettings:
    directory: str = "output"
    report_filename: str = "sales_report.json"
    rejected_filename: str = "rejected_records.json"
    pretty_print: bool = True
    overwrite: bool = False


@dataclass(frozen=True)
class ProcessingSettings:
    validation_mode: ValidationMode = ValidationMode.LENIENT
    duplicate_policy: DuplicatePolicy = DuplicatePolicy.KEEP_FIRST
    allowed_currencies: tuple[str, ...] = ("MXN", "USD", "EUR")
    reporting_timezone: str = "America/Mexico_City"
    ranking_limit: int = 5


@dataclass(frozen=True)
class LogSettings:
    level: str = "INFO"
    format: str = "json"
    console_level: str = "inherit"
    file_level: str = "inherit"
    console_enabled: bool = True
    file_enabled: bool = False
    directory: str = "logs"
    filename: str = "application.log"
    max_bytes: int = 1_048_576
    backup_count: int = 3


@dataclass(frozen=True)
class Settings:
    input: InputSettings = field(default_factory=InputSettings)
    output: OutputSettings = field(default_factory=OutputSettings)
    processing: ProcessingSettings = field(default_factory=ProcessingSettings)
    logging: LogSettings = field(default_factory=LogSettings)


def _json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise SalesError("Duplicate JSON configuration key.")
    return obj


def _check_yaml(node: Node | None, seen: set[int]) -> None:
    if node is None or id(node) in seen:
        return
    seen.add(id(node))
    if isinstance(node, MappingNode):
        names = set()
        for key, value in node.value:
            if not isinstance(key, ScalarNode) or key.tag != "tag:yaml.org,2002:str":
                raise SalesError("YAML configuration keys must be strings.")
            if key.value in names:
                raise SalesError("Duplicate YAML configuration key.")
            names.add(key.value)
            _check_yaml(value, seen)
    elif isinstance(node, SequenceNode):
        for child in node.value:
            _check_yaml(child, seen)


def _mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise SalesError("Configuration sections must be mappings with string keys.")
    return cast(dict[str, object], value)


def read_mapping(path: Path) -> dict[str, object]:
    """Read a single mapping, rejecting duplicate keys and unsafe YAML tags."""
    try:
        with path.open(encoding="utf-8-sig") as stream:
            if path.suffix.lower() == ".json":
                return _mapping(json.load(stream, object_pairs_hook=_json_object))
            if path.suffix.lower() not in {".yaml", ".yml"}:
                raise SalesError("Configuration extension must be YAML or JSON.")
            content = stream.read()
            _check_yaml(yaml.compose(content, Loader=yaml.SafeLoader), set())
            return _mapping(yaml.safe_load(content))
    except (
        OSError,
        UnicodeError,
        yaml.YAMLError,
        json.JSONDecodeError,
        RecursionError,
    ) as error:
        raise SalesError("Could not read configuration.") from error


def _section[T: InputSettings | OutputSettings | ProcessingSettings | LogSettings](
    default: T, values: dict[str, object]
) -> T:
    # All callers supply one of the four settings dataclasses.
    names = {item.name for item in fields(default)}
    for key, value in values.items():
        if key not in names:
            raise SalesError(f"Unknown configuration field: {key}.")
        original = getattr(default, key)
        if isinstance(original, (ValidationMode, DuplicatePolicy)):
            if not isinstance(value, str):
                raise SalesError(f"Invalid processing policy: {key}.")
            values[key] = type(original)(value)
        elif isinstance(original, tuple):
            if (
                not isinstance(value, (tuple, list))
                or not value
                or any(
                    not isinstance(code, str) or not re.fullmatch(r"[A-Z]{3}", code)
                    for code in value
                )
            ):
                raise SalesError(
                    "Currencies must be a nonempty sequence of uppercase codes."
                )
            values[key] = tuple(dict.fromkeys(value))
        elif type(value) is not type(original) or (
            isinstance(value, str) and not value.strip()
        ):
            raise SalesError(f"Invalid configuration type or blank value: {key}.")
    return replace(default, **values)  # type: ignore[arg-type]


def load_settings(
    path: Path | None,
    *,
    environment: Mapping[str, str],
    overrides: Mapping[str, Mapping[str, object]],
    log_path: Path | None = None,
) -> Settings:
    """Apply defaults, logging defaults, application file, environment, and CLI."""
    source = read_mapping(path) if path else {}
    sections = ("input", "output", "processing", "logging")
    if source.keys() - set(sections):
        raise SalesError("Unknown configuration section.")
    values = {name: _mapping(source.get(name, {})).copy() for name in sections}
    if log_path:
        values["logging"] = read_mapping(log_path) | values["logging"]
    for suffix, section, key in (
        ("INPUT_DIR", "input", "directory"),
        ("OUTPUT_DIR", "output", "directory"),
        ("LOG_LEVEL", "logging", "level"),
    ):
        if (value := environment.get(f"SALES_REPORT_{suffix}")) is not None:
            values[section][key] = value
    for name, changes in overrides.items():
        values[name].update(changes)
    try:
        settings = Settings(
            _section(InputSettings(), values["input"]),
            _section(OutputSettings(), values["output"]),
            _section(ProcessingSettings(), values["processing"]),
            _section(LogSettings(), values["logging"]),
        )
        "".encode(settings.input.encoding)
        ZoneInfo(settings.processing.reporting_timezone)
    except (ValueError, LookupError, ZoneInfoNotFoundError) as error:
        raise SalesError(f"Invalid configuration: {error}") from error
    inp, out, proc, log = (
        settings.input,
        settings.output,
        settings.processing,
        settings.logging,
    )
    if len(inp.delimiter) != 1 or inp.delimiter in '\r\n"\0':
        raise SalesError("Delimiter must be one non-quote, non-newline character.")
    if Path(inp.pattern).name != inp.pattern or inp.pattern in {".", ".."}:
        raise SalesError("Input pattern must be a filename glob.")
    if out.report_filename.casefold() == out.rejected_filename.casefold():
        raise SalesError("Report and rejects require distinct filenames.")
    if proc.ranking_limit < 1 or log.max_bytes < 1 or log.backup_count < 1:
        raise SalesError("Ranking and rotation limits must be positive.")
    levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if (
        log.level not in levels
        or log.format not in {"json", "text"}
        or {log.console_level, log.file_level} - (levels | {"inherit"})
    ):
        raise SalesError("Unknown logging level or format.")
    return settings
