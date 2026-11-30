import asyncio
import ssl
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path

import httpx
import pytest
import respx

from lab_07_01_resilient_http_client.client import (
    AsyncResilientHttpClient,
    ResilientHttpClient,
    endpoint,
)
from lab_07_01_resilient_http_client.config import (
    ConfigurationError,
    HttpConfig,
    RetryConfig,
    Settings,
    load_settings,
    origin,
)
from lab_07_01_resilient_http_client.errors import (
    AuthenticationFailure,
    ConnectionFailure,
    HttpFailure,
    NotFound,
    RequestTimeout,
    ResponseValidationError,
    RetryExhausted,
)
from lab_07_01_resilient_http_client.resilience import retry_after

NOW = datetime(2026, 1, 15, tzinfo=UTC)


@pytest.mark.parametrize(
    "path",
    [
        "https://other.test/x",
        "//other.test",
        "/%2fhost",
        "/../root",
        "/a?token=secret",
        "/a#secret",
        "/%5cX",
        "/%00",
    ],
)
def test_endpoint_rejects_untrusted_paths(path: str) -> None:
    with pytest.raises(ConfigurationError):
        endpoint("http://localhost", path)


@pytest.mark.parametrize(
    "value",
    [
        "ftp://localhost",
        "http://",
        "http://user:secret@localhost",
        "http://localhost/a",
        "http://localhost?secret=x",
        "http://localhost:0",
        "http://localhost:xyz",
        "http://local host",
    ],
)
def test_origin_rejects_invalid_values(value: str) -> None:
    with pytest.raises(ConfigurationError):
        origin(value)
    with pytest.raises(ConfigurationError):
        origin("http://192.0.2.10:8081", local=True)


def test_configuration_precedence(tmp_path: Path) -> None:
    file = tmp_path / "config.yaml"
    file.write_text(
        "http: {base_url: 'http://127.0.0.1:8001', timeout: {read: 3}}\n"
        "retry: {max_attempts: 2}\n"
    )
    result = load_settings(
        file,
        {
            "HTTP_CLIENT_BASE_URL": "http://localhost:8002",
            "HTTP_CLIENT_READ_TIMEOUT": "5",
        },
        {"MAX_ATTEMPTS": 3},
    )
    assert result.http.base_url == "http://localhost:8002"
    assert result.http.timeout.read == 5 and result.retry.max_attempts == 3
    assert origin("http://[::1]:8081/", local=True) == "http://[::1]:8081"


@pytest.mark.parametrize(
    "value",
    [
        "[]",
        "[",
        "http: []",
        "retry: {backoff_factor: 0.1}",
        "http: {timeout: {read: .inf}}",
        "retry: {max_attempts: true}",
        "retry: {max_delay: 0.1}",
        "retry: {retryable_status_codes: [401]}",
        "http: {limits: {max_connections: 1}}",
        "log_level: TRACE",
    ],
)
def test_invalid_configuration(tmp_path: Path, value: str) -> None:
    file = tmp_path / "config.yaml"
    file.write_text(value)
    with pytest.raises(ConfigurationError):
        load_settings(file, {"HTTP_CLIENT_BASE_URL": "http://localhost"}, {})


def test_real_respx_intercepts_query() -> None:
    url = "http://127.0.0.1:18080/x"
    with respx.mock as router:
        expected = router.get(url, params={"page": "2"}).mock(
            return_value=httpx.Response(200, json={"ok": True})
        )
        with ResilientHttpClient(Settings()) as client:
            assert client.get_json("/x", params={"page": 2}) == {"ok": True}
        assert expected.called and client.http.is_closed


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, AuthenticationFailure),
        (403, AuthenticationFailure),
        (404, NotFound),
        (302, HttpFailure),
        (422, HttpFailure),
    ],
)
def test_permanent_status_does_not_retry(status: int, error: type[HttpFailure]) -> None:
    transport = httpx.MockTransport(
        lambda _: httpx.Response(status, headers={"location": "http://other.test"})
    )
    with (
        ResilientHttpClient(
            Settings(), transport=transport, wait=lambda _: pytest.fail("retry")
        ) as client,
        pytest.raises(error),
    ):
        client.get_json("/x")
    assert client.metrics["attempts"] == client.metrics["http_errors"] == 1


def test_backoff_metrics_and_retry_after() -> None:
    failures = iter([(503, {}), (429, {"Retry-After": "3"}), (200, {})])
    waits: list[float] = []

    def handle(request: httpx.Request) -> httpx.Response:
        status, headers = next(failures)
        assert request.extensions["timeout"]["read"] <= 10
        return httpx.Response(status, headers=headers, json={"ok": True})

    with ResilientHttpClient(
        Settings(retry=RetryConfig(jitter=True)),
        transport=httpx.MockTransport(handle),
        wait=waits.append,
        random_value=lambda: 0.5,
        wall_clock=lambda: NOW,
    ) as client:
        assert client.get_json("/x") == {"ok": True}
    assert waits == [0.25, 3]
    assert (
        client.metrics["logical_requests"] == client.metrics["completed_requests"] == 1
    )
    assert client.metrics["attempts"] == 3 and client.metrics["retries"] == 2


@pytest.mark.parametrize("header", ["bogus", "-1", None])
def test_retry_after_invalid(header: str | None) -> None:
    assert retry_after(header, NOW) is None


def test_retry_after_http_date() -> None:
    from datetime import timedelta

    assert (
        retry_after(format_datetime(NOW + timedelta(seconds=12), usegmt=True), NOW)
        == 12
    )
    assert (
        retry_after(format_datetime(NOW - timedelta(seconds=12), usegmt=True), NOW) == 0
    )


@pytest.mark.parametrize("header", ["0", "120"])
def test_retry_budget_or_attempts(header: str) -> None:
    delays: list[float] = []
    with (
        ResilientHttpClient(
            Settings(retry=RetryConfig(max_attempts=2, jitter=False)),
            transport=httpx.MockTransport(
                lambda _: httpx.Response(503, headers={"Retry-After": header})
            ),
            wait=delays.append,
        ) as client,
        pytest.raises(RetryExhausted) as error,
    ):
        client.get_json("/x")
    assert isinstance(error.value.__cause__, HttpFailure)
    assert delays == ([0.5] if header == "0" else [])
    assert client.metrics["attempts"] == (2 if header == "0" else 1)


@pytest.mark.parametrize(
    "kind", [httpx.ReadTimeout, httpx.ConnectError, httpx.WriteError, httpx.PoolTimeout]
)
def test_transport_mapping_and_retry_selection(
    kind: type[httpx.TransportError],
) -> None:
    delays: list[float] = []
    settings = Settings(retry=RetryConfig(max_attempts=2))

    def handler(request: httpx.Request) -> httpx.Response:
        raise kind("secret request", request=request)

    expected: type[Exception] = {
        httpx.ReadTimeout: RetryExhausted,
        httpx.ConnectError: RetryExhausted,
        httpx.WriteError: ConnectionFailure,
        httpx.PoolTimeout: RequestTimeout,
    }[kind]
    with (
        ResilientHttpClient(
            settings, transport=httpx.MockTransport(handler), wait=delays.append
        ) as client,
        pytest.raises(expected) as error,
    ):
        client.get_json("/x")
    assert isinstance(error.value.__cause__, kind)
    assert "secret" not in str(error.value)
    assert len(delays) == int(expected is RetryExhausted)


def test_tls_and_post_are_never_retried() -> None:
    def certificate(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(
            "Certificate failed"
        ) from ssl.SSLCertVerificationError("invalid")

    with (
        ResilientHttpClient(
            Settings(),
            transport=httpx.MockTransport(certificate),
            wait=lambda _: pytest.fail(),
        ) as client,
        pytest.raises(ConnectionFailure),
    ):
        client.get_json("/x")

    def post(request: httpx.Request) -> httpx.Response:
        assert request.content == b'{"name":"demo"}'
        return httpx.Response(503)

    with (
        ResilientHttpClient(
            Settings(),
            transport=httpx.MockTransport(post),
            wait=lambda _: pytest.fail(),
        ) as client,
        pytest.raises(HttpFailure),
    ):
        client.request("POST", "/x", json_data={"name": "demo"})


@pytest.mark.parametrize(
    ("content_type", "content"),
    [("text/plain", b"{}"), ("application/json", b"not json")],
)
def test_json_validates_media_and_syntax(content_type: str, content: bytes) -> None:
    with (
        ResilientHttpClient(
            Settings(),
            transport=httpx.MockTransport(
                lambda _: httpx.Response(
                    200, headers={"Content-Type": content_type}, content=content
                )
            ),
        ) as client,
        pytest.raises(ResponseValidationError),
    ):
        client.get_json("/x")
    assert client.metrics["attempts"] == 1


def test_json_no_content_and_plus_json() -> None:
    with ResilientHttpClient(
        Settings(),
        transport=httpx.MockTransport(
            lambda request: (
                httpx.Response(204)
                if request.url.path == "/none"
                else httpx.Response(
                    200,
                    headers={"Content-Type": "application/example+json"},
                    content=b"{}",
                )
            )
        ),
    ) as client:
        assert client.get_json("/none") is None
        assert client.get_json("/some") == {}


@pytest.mark.asyncio
async def test_async_retry_and_deadline() -> None:
    responses = iter([503, 200])
    delays: list[float] = []

    async def wait(seconds: float) -> None:
        delays.append(seconds)

    async with AsyncResilientHttpClient(
        Settings(retry=RetryConfig(jitter=False)),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(next(responses), json={"ok": True})
        ),
        wait=wait,
    ) as client:
        assert await client.get_json("/x") == {"ok": True}
    assert delays == [0.5] and client.http.is_closed

    async def slow(_: httpx.Request) -> httpx.Response:
        await asyncio.sleep(10)
        return httpx.Response(200)

    async with AsyncResilientHttpClient(
        Settings(http=HttpConfig(), retry=RetryConfig(max_elapsed_seconds=0.01)),
        transport=httpx.MockTransport(slow),
    ) as client:
        with pytest.raises(RequestTimeout, match="deadline"):
            await client.get_json("/x")
