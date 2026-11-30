from unittest.mock import Mock

import pytest

from lab_03_01_retry_decorator import main as cli


def test_show_menu(retry_configuration, capsys):
    cli.show_menu(retry_configuration)

    output = capsys.readouterr().out

    assert "AXITY PYTHON LABS" in output
    assert "Max attempts: 4" in output
    assert "Real waiting: Disabled" in output
    assert "0. Exit" in output


def test_show_menu_real_waiting(
    retry_configuration,
    capsys,
):
    retry_configuration["real_waiting"] = True

    cli.show_menu(retry_configuration)

    assert "Real waiting: Enabled" in capsys.readouterr().out


def test_simulated_sleep(recorded_delays, capsys):
    sleep = cli.create_sleep_function(
        recorded_delays,
        real_waiting=False,
    )

    sleep(2)

    assert recorded_delays == [2]
    assert "Waiting 2.00 seconds" in capsys.readouterr().out


def test_real_sleep(recorded_delays, monkeypatch):
    mocked_sleep = Mock()

    monkeypatch.setattr(
        cli.time,
        "sleep",
        mocked_sleep,
    )

    sleep = cli.create_sleep_function(
        recorded_delays,
        real_waiting=True,
    )

    sleep(2)

    assert recorded_delays == [2]
    mocked_sleep.assert_called_once_with(2)


def test_configure_valid_retry(
    retry_configuration,
    monkeypatch,
    capsys,
):
    inputs = iter(["6", "1", "2", "5"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = cli.configure_retry(retry_configuration)

    assert result["max_attempts"] == 6
    assert result["initial_delay"] == 1
    assert result["backoff_factor"] == 2
    assert result["max_delay"] == 5

    assert retry_configuration["max_attempts"] == 4

    assert "Configuration updated" in capsys.readouterr().out


@pytest.mark.parametrize(
    "values",
    [
        ["0", "1", "2", "10"],
        ["invalid"],
        ["4", "-1", "2", "10"],
        ["4", "1", "0.5", "10"],
        ["4", "10", "2", "5"],
    ],
)
def test_configure_invalid_retry(
    retry_configuration,
    monkeypatch,
    capsys,
    values,
):
    inputs = iter(values)

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    result = cli.configure_retry(retry_configuration)

    assert result is retry_configuration
    assert "Configuration error" in capsys.readouterr().out


def test_show_backoff_schedule(
    retry_configuration,
    capsys,
):
    cli.show_backoff_schedule(retry_configuration)

    output = capsys.readouterr().out

    assert "After attempt 1: 1.00 seconds" in output
    assert "After attempt 2: 2.00 seconds" in output
    assert "After attempt 3: 4.00 seconds" in output
    assert "Maximum accumulated waiting: 7.00" in output


def test_show_backoff_schedule_single_attempt(
    retry_configuration,
    capsys,
):
    retry_configuration["max_attempts"] = 1

    cli.show_backoff_schedule(retry_configuration)

    output = capsys.readouterr().out

    assert "After attempt" not in output
    assert "Maximum accumulated waiting: 0.00" in output


@pytest.mark.parametrize(
    "scenario,attempts,retries,waiting,expected",
    [
        ("success", 1, 0, 0, "RESULT"),
        ("transient", 3, 2, 3, "RESULT"),
        ("permanent", 1, 0, 0, "PermanentServiceError"),
        ("unavailable", 4, 3, 7, "TransientServiceError"),
    ],
)
def test_execute_scenario(
    retry_configuration,
    capsys,
    scenario,
    attempts,
    retries,
    waiting,
    expected,
):
    cli.execute_scenario(
        scenario,
        retry_configuration,
    )

    output = capsys.readouterr().out

    assert expected in output
    assert f"Total attempts: {attempts}" in output
    assert f"Total retries: {retries}" in output
    assert f"Calculated waiting: {waiting:.2f}" in output


def test_execute_transient_scenario_exhausted(
    retry_configuration,
    capsys,
):
    retry_configuration["max_attempts"] = 2

    cli.execute_scenario(
        "transient",
        retry_configuration,
        failures_before_success=5,
    )

    output = capsys.readouterr().out

    assert "TransientServiceError" in output
    assert "Total attempts: 2" in output
    assert "Total retries: 1" in output


@pytest.mark.parametrize(
    "option,scenario",
    [
        ("1", "SUCCESS"),
        ("3", "PERMANENT"),
        ("4", "UNAVAILABLE"),
    ],
)
def test_menu_service_options(
    monkeypatch,
    capsys,
    option,
    scenario,
):
    inputs = iter([option, "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    output = capsys.readouterr().out

    assert f"SCENARIO: {scenario}" in output
    assert "Goodbye!" in output


def test_menu_transient_scenario(monkeypatch, capsys):
    inputs = iter(["2", "2", "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    output = capsys.readouterr().out

    assert "SCENARIO: TRANSIENT" in output
    assert "Total attempts: 3" in output


@pytest.mark.parametrize("failures", ["-1", "invalid"])
def test_menu_invalid_failures(
    monkeypatch,
    capsys,
    failures,
):
    inputs = iter(["2", failures, "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    assert "Invalid input" in capsys.readouterr().out


def test_menu_configure_retry(monkeypatch, capsys):
    inputs = iter(["5", "6", "1", "2", "5", "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    output = capsys.readouterr().out

    assert "Configuration updated" in output
    assert "Max attempts: 6" in output


def test_menu_backoff_schedule(monkeypatch, capsys):
    inputs = iter(["6", "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    assert "BACKOFF SCHEDULE" in capsys.readouterr().out


def test_menu_toggle_waiting(monkeypatch, capsys):
    inputs = iter(["7", "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    output = capsys.readouterr().out

    assert "Waiting mode updated" in output
    assert "Real waiting: Enabled" in output

    assert cli.DEFAULT_CONFIGURATION["real_waiting"] is False


def test_menu_invalid_option(monkeypatch, capsys):
    inputs = iter(["99", "0"])

    monkeypatch.setattr(
        "builtins.input",
        lambda _: next(inputs),
    )

    cli.run_menu()

    assert "Invalid option" in capsys.readouterr().out


def test_main_successful_exit(monkeypatch, capsys):
    monkeypatch.setattr(
        "builtins.input",
        lambda _: "0",
    )

    assert cli.main() == 0
    assert "Goodbye!" in capsys.readouterr().out


@pytest.mark.parametrize(
    "exception",
    [KeyboardInterrupt, EOFError],
)
def test_main_interrupted(
    monkeypatch,
    capsys,
    exception,
):
    mocked_input = Mock(side_effect=exception)

    monkeypatch.setattr(
        "builtins.input",
        mocked_input,
    )

    assert cli.main() == 0
    assert "Application interrupted" in capsys.readouterr().out


def test_module_entry_point(monkeypatch, capsys):
    import runpy
    import sys

    module_name = "lab_03_01_retry_decorator.main"

    monkeypatch.delitem(
        sys.modules,
        module_name,
        raising=False,
    )

    monkeypatch.setattr(
        "builtins.input",
        lambda _: "0",
    )

    with pytest.raises(SystemExit) as error:
        runpy.run_module(
            module_name,
            run_name="__main__",
        )

    assert error.value.code == 0
    assert "Goodbye!" in capsys.readouterr().out
