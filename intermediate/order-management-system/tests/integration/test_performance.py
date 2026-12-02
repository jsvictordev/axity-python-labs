import json
import os
import pstats
from pathlib import Path

import httpx
import pytest
from pydantic import HttpUrl

from order_management.analytics import analyze, demo_orders
from order_management.exceptions import ValidationError
from order_management.main import main
from order_management.performance import benchmark_cpu, benchmark_io
from order_management.performance_provider import local_provider

pytestmark = pytest.mark.integration


@pytest.mark.multiprocessing
@pytest.mark.concurrency
def test_spawn_results_and_granularity_match() -> None:
    workers = min(2, os.cpu_count() or 1)
    orders = demo_orders()
    baseline = analyze(orders, 19, "sequential", batch_size=19)
    assert baseline.scenario_count == 19
    assert analyze(orders, 19, "threads", workers, batch_size=1) == baseline
    assert analyze(orders, 19, "processes", workers, batch_size=7) == baseline
    with pytest.raises(ValidationError):
        analyze(orders, 0, "sequential")
    with pytest.raises(ValidationError):
        analyze(orders, 19, "sequential", workers=17, batch_size=1)


@pytest.mark.performance
@pytest.mark.multiprocessing
def test_cpu_report_smoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    report = benchmark_cpu("small", 1, 1, 100)
    assert report["equivalent"] is True
    assert (tmp_path / "artifacts/performance/cpu-benchmark.json").exists()
    with pytest.raises(ValidationError):
        benchmark_cpu("small", 1, 1, 801)


@pytest.mark.performance
@pytest.mark.http_socket
def test_io_report_smoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    report = benchmark_io(3, 2, 2)
    assert report["equivalent"] is True
    path = tmp_path / "artifacts/performance/io-benchmark.json"
    recorded = json.loads(path.read_text())
    assert recorded["strategies"]["sequential"]["peak_concurrency"] == 1
    for strategy in ("threads", "async"):
        metrics = recorded["strategies"][strategy]
        assert metrics["active_at_end"] == metrics["errors"] == 0
        assert metrics["requests"] == 6 and metrics["peak_concurrency"] == 2


@pytest.mark.performance
def test_cli_demo_micro_and_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(["concurrency", "demo", "--workers", "2"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "workers": 2,
        "expected": 2000,
        "actual": 2000,
    }
    assert main(["benchmark", "micro"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["equivalent"] and len(report["seconds"]) == 5
    assert main(["profile", "analytics", "--size", "small", "--sort", "calls"]) == 0
    captured = capsys.readouterr()
    assert "function calls" in captured.err
    profile = pstats.Stats(json.loads(captured.out)["profile"])
    assert "calculate_batch" in profile.get_stats_profile().func_profiles
    with pytest.raises(SystemExit, match="2"):
        main(["concurrency", "demo", "--workers", "0"])
    monkeypatch.setenv("ANALYTICS_MAX_WORKERS", "1")
    assert main(["benchmark", "cpu", "--workers", "2"]) == 2


@pytest.mark.http_socket
def test_cli_fetch_strategies(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with local_provider(latency=0) as url:
        monkeypatch.setenv("INVENTORY_PROVIDER_BASE_URL", str(url))
        for strategy in ("sequential", "threads", "async"):
            assert (
                main(
                    [
                        "concurrency",
                        "fetch",
                        "--strategy",
                        strategy,
                        "--products",
                        "2",
                        "--workers",
                        "2",
                    ]
                )
                == 0
            )
            result = json.loads(capsys.readouterr().out)
            assert [item["status"] for item in result] == ["available", "available"]
    monkeypatch.setenv("INVENTORY_MAX_CONCURRENCY", "invalid")
    assert main(["concurrency", "fetch", "--strategy", "async"]) == 2


def test_cli_inventory_relays_authenticated_request(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    identifier = "00000000-0000-0000-0000-000000000001"
    monkeypatch.delenv("OMS_ACCESS_TOKEN", raising=False)
    assert main(["inventory", "check", "--order-id", identifier]) == 2
    monkeypatch.setenv("OMS_ACCESS_TOKEN", "fixture-token")
    monkeypatch.setenv("OMS_API_BASE_URL", "http://example.org")
    assert main(["inventory", "check", "--order-id", identifier]) == 2

    url = HttpUrl("http://127.0.0.1:8000")
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer fixture-token"
        assert request.url.path == f"/api/v1/orders/{identifier}/inventory"
        return httpx.Response(200, json={"order_id": identifier})

    def build_client(**kwargs: object) -> httpx.Client:
        assert kwargs["base_url"] == httpx.URL(str(url))
        return real_client(transport=httpx.MockTransport(handler), base_url=str(url))

    monkeypatch.setenv("OMS_API_BASE_URL", str(url))
    monkeypatch.setattr("order_management.performance_cli.httpx.Client", build_client)
    assert main(["inventory", "check", "--order-id", identifier]) == 0
    assert json.loads(capsys.readouterr().out)["order_id"] == identifier
