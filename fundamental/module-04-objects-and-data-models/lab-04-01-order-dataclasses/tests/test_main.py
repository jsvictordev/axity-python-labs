import runpy
import sys
from unittest.mock import Mock

import pytest

from lab_04_01_order_dataclasses.main import main

MODULE = "lab_04_01_order_dataclasses.main"


def test_menu_options(monkeypatch, capsys):
    monkeypatch.setattr(
        "builtins.input",
        Mock(
            side_effect=[
                "1",
                "2",
                "7",
                "3",
                "BAD",
                "3",
                "PROD-003",
                "2",
                "4",
                "PROD-003",
                "5",
                "PROD-001",
                "4",
                "6",
                "PROD-001",
                "0.15",
                "14",
                "12",
                "9",
                "10",
                "11",
                "12",
                "13",
                "8",
                "pending",
                "4",
                "PROD-001",
                "bad",
                "0",
            ]
        ),
    )
    assert main() == 0
    output = capsys.readouterr().out
    for text in (
        "AXITY PYTHON LABS",
        "Sample order created",
        "Subtotal: 250.00",
        "Discount: 20.00",
        "Tax: 36.80",
        "Total: 296.80",
        "Unknown product",
        "Same ID:",
        "ExpressDelivery: 50.00",
        "Composition:",
        "RegularLabel",
        "attrs:",
        "Status: PENDING",
        "Only draft orders can be edited",
        "Invalid option.",
        "Goodbye.",
    ):
        assert text in output


@pytest.mark.parametrize(
    ("error", "code", "message"),
    [
        (EOFError, 0, "End of input"),
        (KeyboardInterrupt, 130, "Interrupted"),
    ],
)
def test_controlled_exit(monkeypatch, capsys, error, code, message):
    monkeypatch.setattr("builtins.input", Mock(side_effect=error))
    assert main() == code
    assert message in capsys.readouterr().out


def test_module_entry_point(monkeypatch):
    monkeypatch.delitem(sys.modules, MODULE)
    monkeypatch.setattr("builtins.input", Mock(return_value="0"))
    with pytest.raises(SystemExit) as caught:
        runpy.run_module(MODULE, run_name="__main__")
    assert caught.value.code == 0
