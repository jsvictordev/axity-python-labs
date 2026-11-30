import json
from datetime import date
from decimal import Decimal
from enum import Enum
from pathlib import Path

import pytest
import yaml

from lab_06_01_csv_ingestion_and_reporting.config import load_settings
from lab_06_01_csv_ingestion_and_reporting.contracts import SalesError
from lab_06_01_csv_ingestion_and_reporting.json_exporter import (
    ReportEncoder,
    publish_json,
)
from lab_06_01_csv_ingestion_and_reporting.paths import discover, output_path, scoped


@pytest.mark.parametrize("suffix", [".json", ".yaml"])
def test_precedence(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / ("app" + suffix)
    payload = {
        "input": {"directory": "file"},
        "processing": {"ranking_limit": 3, "allowed_currencies": ["USD", "USD"]},
        "logging": {"level": "ERROR"},
    }
    path.write_text(
        json.dumps(payload) if suffix == ".json" else yaml.safe_dump(payload)
    )
    logs = tmp_path / "log.yaml"
    logs.write_text("level: WARNING\nfile_enabled: true\n")
    config = load_settings(
        path,
        log_path=logs,
        environment={
            "SALES_REPORT_INPUT_DIR": "env",
            "SALES_REPORT_LOG_LEVEL": "DEBUG",
        },
        overrides={"input": {"directory": "cli"}},
    )
    assert config.input.directory == "cli"
    assert config.logging.level == "DEBUG" and config.logging.file_enabled
    assert config.processing.ranking_limit == 3
    assert config.processing.allowed_currencies == ("USD",)


@pytest.mark.parametrize(
    ("extension", "text"),
    [
        (".yaml", ""),
        (".yaml", "["),
        (".yaml", "wrong: 1"),
        (".yaml", "input: []"),
        (".yaml", "input: {unknown: false}"),
        (".yaml", "input: {directory: 1}"),
        (".yaml", "input: {directory: ' '}"),
        (".yaml", "input: {recursive: 1}"),
        (".yaml", "input: {delimiter: ';;'}"),
        (".yaml", "input: {pattern: '../*.csv'}"),
        (".yaml", "input: {encoding: no-codec}"),
        (".yaml", "input: {pattern: a, pattern: b}"),
        (".yaml", "1: value"),
        (".yaml", "input: !!python/object:builtins.object {}"),
        (".yaml", "processing: {allowed_currencies: [mxn]}"),
        (".yaml", "processing: {validation_mode: UNKNOWN}"),
        (".yaml", "processing: {validation_mode: 2}"),
        (".yaml", "processing: {reporting_timezone: Mars/Base}"),
        (".yaml", "processing: {ranking_limit: 0}"),
        (".yaml", "output: {report_filename: rejected_records.json}"),
        (".yaml", "logging: {level: VERBOSE}"),
        (".yaml", "logging: {format: xml}"),
        (".yaml", "logging: {file_level: VERBOSE}"),
        (".json", '{"input": {}, "input": {}}'),
        (".json", "{"),
        (".txt", "{}"),
    ],
)
def test_invalid_config(tmp_path: Path, extension: str, text: str) -> None:
    path = tmp_path / ("app" + extension)
    path.write_text(text)
    with pytest.raises(SalesError):
        load_settings(path, environment={}, overrides={})


def test_scoped_paths_and_recursive_discovery(tmp_path: Path) -> None:
    root = tmp_path / "root"
    sub = root / "nested"
    sub.mkdir(parents=True)
    target = sub / "file.csv"
    target.touch()
    assert discover(root, ".", "*.csv", False) == ()
    assert discover(root, ".", "*.csv", True) == (target,)
    with pytest.raises(SalesError, match="does not exist"):
        discover(root, "missing", "*.csv", False)
    with pytest.raises(SalesError, match="extension"):
        scoped(root, "image.png", (".csv",))
    outside = tmp_path / "outside.csv"
    outside.touch()
    (root / "escape.csv").symlink_to(outside)
    with pytest.raises(SalesError, match="escapes"):
        discover(root, ".", "*.csv", False)
    with pytest.raises(SalesError, match="plain"):
        output_path(root, ".", "../report.json", ".json")
    (root / "report.json").symlink_to(target)
    with pytest.raises(SalesError, match="symbolic"):
        output_path(root, ".", "report.json", ".json")
    (root / "directory.json").mkdir()
    with pytest.raises(SalesError, match="regular file"):
        output_path(root, ".", "directory.json", ".json")
    (root / "loop").symlink_to(root / "loop")
    with pytest.raises(SalesError, match="resolved"):
        scoped(root, "loop")


def test_atomic_publication_and_stage_cleanup(tmp_path: Path) -> None:
    existing = tmp_path / "current.json"
    other = tmp_path / "other.json"
    existing.write_text("original")
    with pytest.raises(FileExistsError):
        publish_json({other: [1], existing: [2]}, overwrite=False, pretty=True)
    assert not other.exists() and existing.read_text() == "original"
    with pytest.raises(TypeError):
        publish_json({existing: [1], other: object()}, overwrite=True, pretty=False)
    assert list(tmp_path.iterdir()) == [existing]
    publish_json(
        {existing: {"value": Decimal("1.20"), "name": "México"}},
        overwrite=True,
        pretty=False,
    )
    assert json.loads(existing.read_text()) == {"value": "1.20", "name": "México"}
    assert "México" in existing.read_text()
    publish_json({other: [1]}, overwrite=False, pretty=True)
    assert json.loads(other.read_text()) == [1]


def test_encoder_supported_types(tmp_path: Path) -> None:
    class Value(Enum):
        READY = 1

    dumped = json.dumps(
        [date(2026, 1, 1), tmp_path, {2, 1}, Value.READY], cls=ReportEncoder
    )
    assert json.loads(dumped) == ["2026-01-01", str(tmp_path), [1, 2], 1]
    with pytest.raises(ValueError, match="Non-finite"):
        json.dumps(Decimal("Infinity"), cls=ReportEncoder)
