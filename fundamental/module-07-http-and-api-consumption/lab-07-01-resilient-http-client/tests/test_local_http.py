"""Check boundaries HTTPX MockTransport cannot simulate on a socket."""

import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from scripts.benchmark_streaming import local_server

from lab_07_01_resilient_http_client.client import ResilientHttpClient
from lab_07_01_resilient_http_client.config import HttpConfig, RetryConfig, Settings
from lab_07_01_resilient_http_client.download import download
from lab_07_01_resilient_http_client.errors import RetryExhausted

pytestmark = [
    pytest.mark.local_http,
    pytest.mark.skipif(
        os.environ.get("RUN_LOCAL_HTTP") != "1",
        reason="requires ephemeral localhost port",
    ),
]


def test_real_body_without_length_and_truncated_response(tmp_path: Path) -> None:
    retry = RetryConfig(max_attempts=2, initial_delay=0)
    with (
        local_server(8192, chunk_size=1024, omit_length=True) as url,
        ResilientHttpClient(
            Settings(
                http=HttpConfig(base_url=url.removesuffix("/fixture")), retry=retry
            )
        ) as client,
    ):
        result = download(client, urlsplit(url).path, "unknown.bin", directory=tmp_path)
    assert result.bytes_written == 8192

    with local_server(4096, chunk_size=1024, truncate=True) as url:
        with (
            ResilientHttpClient(
                Settings(
                    http=HttpConfig(base_url=url.removesuffix("/fixture")), retry=retry
                )
            ) as client,
            pytest.raises(RetryExhausted),
        ):
            download(client, urlsplit(url).path, "truncated.bin", directory=tmp_path)
        assert client.metrics["attempts"] == 2
    assert [path.name for path in tmp_path.iterdir()] == ["unknown.bin"]
