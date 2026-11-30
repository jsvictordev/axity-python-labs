import json
import os
from pathlib import Path

import httpx
import pytest

from lab_07_01_resilient_http_client.config import ConfigurationError
from lab_07_01_resilient_http_client.smocker import MARKER, register, reset

MOCKS = Path(__file__).resolve().parents[1] / "infrastructure/smocker/mocks"


def test_register_uses_yaml_and_named_session() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        if request.method == "GET":
            return httpx.Response(200, json=[])
        assert request.url.params["session"] == MARKER
        assert request.headers["content-type"] == "application/x-yaml"
        assert b"retry-success" in request.content
        return httpx.Response(200)

    with httpx.Client(
        base_url="http://127.0.0.1:18081", transport=httpx.MockTransport(handler)
    ) as client:
        assert register(client, MOCKS) == 28
    assert calls == ["GET", "POST"]


def test_refuse_existing_mocks() -> None:
    with (
        httpx.Client(
            base_url="http://127.0.0.1:18081",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json=[{"request": "foreign"}])
            ),
        ) as client,
        pytest.raises(ConfigurationError, match="contains mocks"),
    ):
        register(client, MOCKS)


@pytest.mark.parametrize(
    "sessions",
    [{}, [1], [{"name": "other", "history": [1]}], [{"name": MARKER, "mocks": []}]],
)
def test_reset_refuses_unverified_sessions(sessions: object) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        return httpx.Response(200, json=sessions)

    with (
        httpx.Client(
            base_url="http://127.0.0.1:18081", transport=httpx.MockTransport(handler)
        ) as client,
        pytest.raises(ConfigurationError),
    ):
        reset(client)


def test_reset_verified_session() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        fixture = [
            {
                "name": MARKER,
                "mocks": [{"response": {"body": json.dumps({"service": MARKER})}}],
            },
            {"name": "Session #1", "history": [], "mocks": []},
        ]
        return httpx.Response(200, json=fixture)

    with httpx.Client(
        base_url="http://127.0.0.1:18081", transport=httpx.MockTransport(handler)
    ) as client:
        reset(client)
    assert calls == ["/sessions", "/reset"]


@pytest.mark.smocker
@pytest.mark.skipif(
    os.environ.get("RUN_SMOCKER") != "1",
    reason="requires dedicated local Compose instance",
)
def test_smocker_workflow(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    from lab_07_01_resilient_http_client.main import main
    from lab_07_01_resilient_http_client.smocker import admin_main

    monkeypatch.setattr("sys.argv", ["admin", "reset"])
    assert admin_main("reset", MOCKS) == 0
    monkeypatch.setattr("sys.argv", ["admin", "register"])
    assert admin_main("register", MOCKS) == 0
    for action in ("mocks", "history"):
        monkeypatch.setattr("sys.argv", ["admin", action])
        assert admin_main(action, MOCKS) == 0
    capsys.readouterr()

    for args in (
        ["products", "get", "PROD-001"],
        ["products", "list", "--page-size", "2"],
        ["products", "list", "--all-pages", "--page-size", "2"],
        ["inventory", "get", "PROD-001"],
        ["async-demo"],
        ["async-demo", "--sequential"],
        ["compare"],
        ["demo", "retry"],
        ["demo", "rate-limit"],
    ):
        assert main(args) == 0
    assert '"recovered_after_429"' in capsys.readouterr().out
    assert main(["products", "get", "UNKNOWN"]) == 6
    assert (
        main(["--read-timeout", "0.05", "--max-attempts", "1", "demo", "timeout"]) == 7
    )
    assert main(["--max-attempts", "2", "demo", "server-error"]) == 7
    assert main(["demo", "invalid-json"]) == 10

    for command, output in (("download", "sync.csv"), ("async-download", "async.csv")):
        assert (
            main(
                [
                    "--output-directory",
                    str(tmp_path),
                    command,
                    "--path",
                    "/api/v1/downloads/catalog.csv",
                    "--output",
                    output,
                    "--progress",
                ]
            )
            == 0
        )
    assert (tmp_path / "sync.csv").read_bytes() == (tmp_path / "async.csv").read_bytes()
