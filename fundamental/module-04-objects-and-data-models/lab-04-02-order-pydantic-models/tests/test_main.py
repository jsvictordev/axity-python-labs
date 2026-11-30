import importlib
import runpy
import shutil
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from lab_04_02_order_pydantic_models.main import main

MODULE = "lab_04_02_order_pydantic_models.main"
cli = importlib.import_module(MODULE)


@pytest.fixture
def lab_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    shutil.copytree(cli.LAB_ROOT / "data", tmp_path / "data")
    monkeypatch.setattr(cli, "LAB_ROOT", tmp_path)
    return tmp_path


def test_every_cli_option(
    lab_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        "builtins.input",
        Mock(
            side_effect=[
                "1",
                "2",
                "12",
                "3",
                str(lab_root / "data" / "order_with_multiple_items.json"),
                "4",
                "5",
                "5",
                "6",
                "7",
                "8",
                "result.json",
                "9",
                "output",
                "9",
                "input",
                "9",
                "invalid",
                "10",
                "11",
                "13",
                "unknown",
                "0",
            ]
        ),
    )
    assert main() == 0
    result = capsys.readouterr().out
    for text in (
        "Valid order: 2 items",
        "Validation errors",
        "Loaded valid order: 3 items",
        "Domain order:",
        "OrderOut:",
        "Python dictionary:",
        "JSON-compatible dictionary:",
        '"display_total"',
        "Exported: result.json",
        '"$defs"',
        "Unknown schema.",
        "Strict error: int_type",
        '"productId"',
        "Dataclass:",
        "attrs:",
        "Invalid option.",
        "Goodbye.",
    ):
        assert text in result
    assert (lab_root / "result.json").is_file()


def test_cli_errors_keep_last_valid_order(
    lab_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    invalid = lab_root / "data" / "invalid_order.json"
    monkeypatch.setattr(
        "builtins.input",
        Mock(
            side_effect=[
                "3",
                str(invalid),
                "3",
                str(lab_root / "missing.json"),
                "8",
                "../escape.json",
                "5",
                "0",
            ]
        ),
    )
    assert main() == 0
    result = capsys.readouterr().out
    assert "Validation errors" in result and "File error:" in result
    assert "inside this lab" in result and "OrderOut: 296.80 MXN" in result


def test_cli_reports_domain_rejection(
    lab_root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from lab_04_02_order_pydantic_models.domain.exceptions import InvalidOrderError

    monkeypatch.setattr(
        cli, "order_in_to_entity", Mock(side_effect=InvalidOrderError("Terms conflict"))
    )
    monkeypatch.setattr("builtins.input", Mock(side_effect=["5", "0"]))
    assert main() == 0
    assert "Error: Terms conflict" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("error", "code", "text"),
    [
        (EOFError, 0, "End of input"),
        (KeyboardInterrupt, 130, "Interrupted"),
    ],
)
def test_controlled_cli_exit(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    error: type[BaseException],
    code: int,
    text: str,
) -> None:
    monkeypatch.setattr("builtins.input", Mock(side_effect=error))
    assert main() == code
    assert text in capsys.readouterr().out


@pytest.mark.parametrize("content", [None, "{}"])
def test_startup_error_is_controlled(
    lab_root: Path, capsys: pytest.CaptureFixture[str], content: str | None
) -> None:
    path = lab_root / "data" / "valid_order.json"
    if content is None:
        path.unlink()
    else:
        path.write_text(content, encoding="utf-8")
    assert main() == 1
    assert (
        "File error" if content is None else "Validation errors"
    ) in capsys.readouterr().out


def test_module_entry_point(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, MODULE)
    monkeypatch.setattr("builtins.input", Mock(return_value="0"))
    with pytest.raises(SystemExit) as caught:
        runpy.run_module(MODULE, run_name="__main__")
    assert caught.value.code == 0
