import asyncio
from collections.abc import AsyncIterator, Iterator
from hashlib import sha256
from pathlib import Path

import httpx
import pytest

from lab_07_01_resilient_http_client.client import (
    AsyncResilientHttpClient,
    ResilientHttpClient,
)
from lab_07_01_resilient_http_client.config import (
    RetryConfig,
    Settings,
    StreamingConfig,
)
from lab_07_01_resilient_http_client.download import Progress, async_download, download
from lab_07_01_resilient_http_client.errors import (
    DownloadFailure,
    DownloadTooLarge,
    IntegrityFailure,
    RetryExhausted,
)

PAYLOAD = b"abc012"
DIGEST = sha256(PAYLOAD).hexdigest()


@pytest.mark.parametrize(
    "name",
    ["../bad.csv", "/absolute.csv", "evil.exe", ".hidden.csv", "nested/file.csv"],
)
def test_reject_invalid_output(tmp_path: Path, name: str) -> None:
    with (
        ResilientHttpClient(
            Settings(), transport=httpx.MockTransport(lambda _: pytest.fail("network"))
        ) as client,
        pytest.raises(DownloadFailure),
    ):
        download(client, "/data", name, directory=tmp_path)


@pytest.mark.parametrize("length", [None, "6", "0"])
def test_stream_length_progress_and_checksum(
    tmp_path: Path, length: str | None
) -> None:
    data = PAYLOAD if length != "0" else b""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["accept-encoding"] == "identity"
        headers = {"content-type": "text/csv"}
        if length is not None:
            headers["content-length"] = length
        return httpx.Response(200, headers=headers, stream=Body(data))

    events: list[Progress] = []
    settings = Settings(streaming=StreamingConfig(chunk_size=2))
    with ResilientHttpClient(
        settings, transport=httpx.MockTransport(handler)
    ) as client:
        result = download(
            client,
            "/data",
            "result.csv",
            directory=tmp_path,
            checksum=sha256(data).hexdigest().upper(),
            progress=events.append,
        )
    assert result.destination.read_bytes() == data
    assert result.bytes_written == len(data) and result.attempts == 1
    assert result.sha256 == sha256(data).hexdigest()
    assert events[-1].percent == (None if length is None else 100)
    assert list(tmp_path.iterdir()) == [result.destination]


class Body(httpx.SyncByteStream):
    def __init__(self, content: bytes, interrupted: bool = False):
        self.content = content
        self.interrupted = interrupted
        self.closed = False

    def __iter__(self) -> Iterator[bytes]:
        yield self.content
        if self.interrupted:
            raise httpx.ReadError("broken")

    def close(self) -> None:
        self.closed = True


def test_interrupted_download_restarts_from_zero(tmp_path: Path) -> None:
    first = Body(b"old", interrupted=True)
    last = Body(PAYLOAD)
    streams = iter([first, last])
    waits: list[float] = []
    with ResilientHttpClient(
        Settings(retry=RetryConfig(jitter=False)),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, stream=next(streams))
        ),
        wait=waits.append,
    ) as client:
        result = download(
            client, "/data", "data.bin", directory=tmp_path, checksum=DIGEST
        )
    assert result.destination.read_bytes() == PAYLOAD and result.attempts == 2
    assert first.closed and last.closed and waits == [0.5]
    assert len(list(tmp_path.iterdir())) == 1


@pytest.mark.parametrize(
    ("status", "headers", "limit", "checksum", "error"),
    [
        (206, {}, 30, None, DownloadFailure),
        (200, {"content-encoding": "gzip"}, 30, None, DownloadFailure),
        (200, {"content-length": "bad"}, 30, None, IntegrityFailure),
        (200, {"content-length": "6"}, 3, None, DownloadTooLarge),
        (200, {}, 3, None, DownloadTooLarge),
        (200, {"content-length": "7"}, 30, None, RetryExhausted),
        (200, {"content-length": "5"}, 30, None, IntegrityFailure),
        (200, {}, 30, "a" * 64, IntegrityFailure),
        (200, {}, 30, "bad", IntegrityFailure),
    ],
)
def test_download_failures_leave_no_temp_files(
    tmp_path: Path,
    status: int,
    headers: dict[str, str],
    limit: int,
    checksum: str | None,
    error: type[Exception],
) -> None:
    settings = Settings(
        streaming=StreamingConfig(max_file_size_bytes=limit),
        retry=RetryConfig(max_attempts=1),
    )
    with (
        ResilientHttpClient(
            settings,
            transport=httpx.MockTransport(
                lambda _: httpx.Response(status, headers=headers, stream=Body(PAYLOAD))
            ),
        ) as client,
        pytest.raises(error),
    ):
        download(client, "/data", "data.bin", directory=tmp_path, checksum=checksum)
    assert list(tmp_path.iterdir()) == []


def test_publication_protects_existing_and_symlink(tmp_path: Path) -> None:
    target = tmp_path / "data.bin"
    target.write_bytes(b"existing")
    with (
        ResilientHttpClient(
            Settings(), transport=httpx.MockTransport(lambda _: pytest.fail())
        ) as client,
        pytest.raises(DownloadFailure),
    ):
        download(client, "/data", target.name, directory=tmp_path)
    assert target.read_bytes() == b"existing"
    with ResilientHttpClient(
        Settings(streaming=StreamingConfig(overwrite=True)),
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=PAYLOAD)),
    ) as client:
        assert (
            download(client, "/data", target.name, directory=tmp_path).destination
            == target
        )
    link = tmp_path / "linked.bin"
    link.symlink_to(target)
    with (
        ResilientHttpClient(
            Settings(streaming=StreamingConfig(overwrite=True)),
            transport=httpx.MockTransport(lambda _: pytest.fail()),
        ) as client,
        pytest.raises(DownloadFailure),
    ):
        download(client, "/data", link.name, directory=tmp_path)


@pytest.mark.asyncio
async def test_async_success_and_cancel_remove_temporary(tmp_path: Path) -> None:
    waiting = asyncio.Event()

    class AsyncBody(httpx.AsyncByteStream):
        async def __aiter__(self) -> AsyncIterator[bytes]:
            yield PAYLOAD
            waiting.set()
            await asyncio.Event().wait()

    async with AsyncResilientHttpClient(
        Settings(),
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=PAYLOAD)),
    ) as client:
        result = await async_download(client, "/data", "ok.csv", directory=tmp_path)
    assert result.sha256 == DIGEST
    async with AsyncResilientHttpClient(
        Settings(streaming=StreamingConfig(chunk_size=2)),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, stream=AsyncBody())
        ),
    ) as client:
        task = asyncio.create_task(
            async_download(client, "/data", "cancel.csv", directory=tmp_path)
        )
        await waiting.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert [file.name for file in tmp_path.iterdir()] == ["ok.csv"]


def test_progress_statistics() -> None:
    info = Progress(20, 40, 2)
    assert (
        info.bytes_per_second == 10
        and info.percent == 50
        and info.remaining_seconds == 2
    )
    assert Progress(0, None, 0).bytes_per_second == 0
    assert Progress(0, 40, 1).remaining_seconds is None


@pytest.mark.asyncio
async def test_cancel_during_disk_write(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from threading import Event

    from lab_07_01_resilient_http_client import download as module

    entered = Event()
    release = Event()
    original = module._Writer.write

    def blocked_write(
        writer: module._Writer, stream: module._Writable, chunk: bytes
    ) -> None:
        entered.set()
        if not release.wait(timeout=5):
            raise OSError("test write did not resume")
        original(writer, stream, chunk)

    monkeypatch.setattr(module._Writer, "write", blocked_write)
    async with AsyncResilientHttpClient(
        Settings(),
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=PAYLOAD)),
    ) as client:
        task = asyncio.create_task(
            async_download(client, "/data", "cancel.bin", directory=tmp_path)
        )
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            await asyncio.sleep(0)
            assert not task.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await task
    assert list(tmp_path.iterdir()) == []
