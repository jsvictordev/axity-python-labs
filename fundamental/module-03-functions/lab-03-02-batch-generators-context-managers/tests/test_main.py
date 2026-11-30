import importlib.util
import runpy
import sys
from unittest.mock import Mock

import pytest

from lab_03_02_batch_generators_context_managers.main import main

MODULE = "lab_03_02_batch_generators_context_managers.main"


def test_all_menu_options(monkeypatch, capsys):
    commands = iter(
        ["1", "2", "3", "4", "5", "8", "5", "2", " COMPLETED ", "6", "7", "9", "0"]
    )
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    assert main() == 0
    output = capsys.readouterr().out
    for text in (
        "AXITY PYTHON LABS",
        "Iterator exhausted.",
        "Generator batches: [[10, 30, 50], [70]]",
        "itertools.batched:",
        "Completed order IDs: [2, 6]",
        "Quantities by order ID:",
        "Unique customers:",
        "Lazy amounts in cents:",
        "Class-based timer:",
        "Generator-based timer:",
        "Status filter: completed",
        "Total records: 5",
        "Total batches: 3",
        "Processed records: 1",
        "Total amount cents: 546",
        "Benchmark batch size: 2",
        "Eager:",
        "Lazy:",
        "Peak memory reduction:",
        "Processing results match.",
        "Goodbye.",
    ):
        assert text in output


@pytest.mark.parametrize(
    ("configuration", "message"),
    [
        (["x"], "invalid literal"),
        (["5", "x"], "invalid literal"),
        (["-1", "2", "all"], "Record count"),
        (["5", "0", ""], "Batch size"),
        (["5", "2", "missing"], "Status must be one of"),
    ],
)
def test_bad_config_preserves_previous_settings(
    configuration, message, monkeypatch, capsys
):
    commands = iter(["unknown", "8", *configuration, "0"])
    monkeypatch.setattr("builtins.input", lambda _: next(commands))
    assert main() == 0
    output = capsys.readouterr().out
    assert "Invalid option." in output
    assert "Error:" in output
    assert message in output
    assert output.count("Total records: 10000") == 3


@pytest.mark.parametrize("status", ["all", ""])
def test_all_filter_values(status, monkeypatch, capsys):
    monkeypatch.setattr(
        "builtins.input", Mock(side_effect=["8", "0", "1", status, "0"])
    )
    assert main() == 0
    assert "Total records: 0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("error", "code", "message"),
    [(EOFError, 0, "End of input"), (KeyboardInterrupt, 130, "Interrupted")],
)
def test_controlled_exit(error, code, message, monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", Mock(side_effect=["8", error]))
    assert main() == code
    assert message in capsys.readouterr().out


def test_module_entry_point(monkeypatch, capsys):
    assert importlib.util.find_spec(MODULE) is not None
    monkeypatch.delitem(sys.modules, MODULE)
    monkeypatch.setattr("builtins.input", Mock(return_value="0"))
    with pytest.raises(SystemExit) as caught:
        runpy.run_module(MODULE, run_name="__main__")
    assert caught.value.code == 0
    assert "Goodbye." in capsys.readouterr().out
