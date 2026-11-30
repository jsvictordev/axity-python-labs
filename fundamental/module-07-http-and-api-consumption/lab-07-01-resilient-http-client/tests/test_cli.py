import json
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

from lab_07_01_resilient_http_client.main import main
from lab_07_01_resilient_http_client.observability import configure_logging


def test_config_command_and_invalid_cli_argument(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["--read-timeout", "2", "show-config"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["http"]["timeout"]["read"] == 2
    assert main(["--base-url", "ftp://invalid", "show-config"]) == 3
    assert main(["async-demo", "--concurrency", "0"]) == 3
    assert main(["products", "list", "--page", "2", "--all-pages"]) == 3
    with pytest.raises(SystemExit) as error:
        main(["unknown"])
    assert error.value.code == 2


def test_keyboard_and_main_module(monkeypatch: pytest.MonkeyPatch) -> None:
    package = "lab_07_01_resilient_http_client"
    monkeypatch.setattr(
        f"{package}.main._sync_command", Mock(side_effect=KeyboardInterrupt)
    )
    assert main(["products", "list"]) == 130
    monkeypatch.setattr("sys.argv", [package, "show-config"])
    with pytest.raises(SystemExit) as error:
        runpy.run_module(package, run_name="__main__")
    assert error.value.code == 0


def test_rotating_log_rejects_link_and_omits_sensitive_fields(tmp_path: Path) -> None:
    file = tmp_path / "run.log"
    logger = configure_logging("INFO", file)
    logger.info(
        "Test event",
        extra={"event": "probe", "execution_id": "x", "authorization": "secret"},
    )
    output = json.loads(file.read_text())
    assert output["event"] == "probe" and "secret" not in file.read_text()
    link = tmp_path / "link.log"
    link.symlink_to(file)
    with pytest.raises(OSError):
        configure_logging("INFO", link)
    configure_logging("INFO", None)
