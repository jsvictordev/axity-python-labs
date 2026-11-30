"""Bounded streaming downloads and atomic publication per attempt."""

import asyncio
import hashlib
import logging
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Protocol

import httpx

from .client import AsyncResilientHttpClient, ResilientHttpClient
from .config import StreamingConfig
from .errors import (
    DownloadFailure,
    DownloadTooLarge,
    IncompleteDownload,
    IntegrityFailure,
)
from .observability import Event
from .resilience import check_status

LOGGER = logging.getLogger("http_client")
HEADERS = {"Accept-Encoding": "identity"}


@dataclass(frozen=True, slots=True)
class Progress:
    bytes_written: int
    expected_bytes: int | None
    elapsed_seconds: float

    @property
    def percent(self) -> float | None:
        if self.expected_bytes is None:
            return None
        return (
            100 * self.bytes_written / self.expected_bytes
            if self.expected_bytes
            else 100.0
        )

    @property
    def bytes_per_second(self) -> float:
        return (
            self.bytes_written / self.elapsed_seconds
            if self.elapsed_seconds > 0
            else 0.0
        )

    @property
    def remaining_seconds(self) -> float | None:
        speed = self.bytes_per_second
        if self.expected_bytes is None or speed <= 0:
            return None
        return max(0, self.expected_bytes - self.bytes_written) / speed


@dataclass(frozen=True, slots=True)
class DownloadResult:
    destination: Path
    bytes_written: int
    sha256: str
    duration_seconds: float
    attempts: int
    content_type: str | None
    http_version: str


def _destination(directory: Path, name: str, overwrite: bool) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name) or Path(
        name
    ).suffix.lower() not in {".csv", ".json", ".bin", ".txt"}:
        raise DownloadFailure("Expected a plain filename with an approved extension.")
    target = directory.resolve() / name
    if target.is_symlink() or (
        target.exists() and (not target.is_file() or not overwrite)
    ):
        raise DownloadFailure("Download destination is unsafe or already exists.")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _expected(response: httpx.Response, limit: int) -> int | None:
    check_status(response)
    if (
        response.status_code != 200
        or response.headers.get("content-encoding", "identity").lower() != "identity"
    ):
        raise DownloadFailure("Expected a complete, identity-encoded response.")
    value = response.headers.get("content-length")
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]{1,20}", value):
        raise IntegrityFailure("Invalid Content-Length.")
    length = int(value)
    if length > limit:
        raise DownloadTooLarge("Declared download size exceeds limit.")
    return length


class _Transfer:
    def __init__(
        self,
        policy: StreamingConfig,
        checksum: str | None,
        progress: Callable[[Progress], None] | None,
        clock: Callable[[], float],
    ):
        if checksum is not None and not re.fullmatch(r"[a-fA-F0-9]{64}", checksum):
            raise IntegrityFailure("Expected a SHA-256 hex digest.")
        self.policy = policy
        self.checksum = checksum.lower() if checksum else None
        self.progress = progress
        self.clock = clock
        self.started = clock()


class _Writable(Protocol):
    def write(self, data: bytes, /) -> int: ...


class _Writer:
    def __init__(self, transfer: _Transfer, expected: int | None):
        self.transfer = transfer
        self.expected = expected
        self.digest = hashlib.sha256()
        self.count = 0
        self.last_update = transfer.started - 1.0

    def write(self, stream: _Writable, chunk: bytes) -> None:
        self.count += len(chunk)
        if self.count > self.transfer.policy.max_file_size_bytes:
            raise DownloadTooLarge("Received download size exceeds limit.")
        if self.expected is not None and self.count > self.expected:
            raise IntegrityFailure("Received more than the declared length.")
        stream.write(chunk)
        self.digest.update(chunk)

    def notify(self, *, final: bool = False) -> None:
        callback = self.transfer.progress
        if callback is not None:
            now = self.transfer.clock()
            if final or now - self.last_update >= 0.25:
                callback(
                    Progress(self.count, self.expected, now - self.transfer.started)
                )
                self.last_update = now

    def finish(self) -> str:
        if self.expected is not None and self.count != self.expected:
            raise IncompleteDownload("Download ended before the declared length.")
        digest = self.digest.hexdigest()
        if self.transfer.checksum is not None and digest != self.transfer.checksum:
            raise IntegrityFailure("SHA-256 did not match.")
        self.notify(final=True)
        return digest


def _publish(temporary: Path, final: Path, overwrite: bool) -> None:
    if overwrite:
        os.replace(temporary, final)
    else:
        os.link(temporary, final)


def _result(
    transfer: _Transfer,
    response: httpx.Response,
    writer: _Writer,
    target: Path,
    attempt: int,
    digest: str,
    execution_id: str,
) -> DownloadResult:
    duration = transfer.clock() - transfer.started
    event: Event = {
        "event": "download_completed",
        "execution_id": execution_id,
        "attempt": attempt,
        "bytes_written": writer.count,
        "duration_seconds": duration,
        "http_version": response.http_version,
    }
    LOGGER.info("Download published", extra=event)
    return DownloadResult(
        target,
        writer.count,
        digest,
        duration,
        attempt,
        response.headers.get("content-type"),
        response.http_version,
    )


def download(
    client: ResilientHttpClient,
    path: str,
    filename: str,
    *,
    directory: Path,
    checksum: str | None = None,
    progress: Callable[[Progress], None] | None = None,
) -> DownloadResult:
    """Stream a complete response and restart from zero on retry."""
    policy = client.settings.streaming
    transfer = _Transfer(policy, checksum, progress, client.clock)
    url = client.url(path)

    def operation(attempt: int, timeout: httpx.Timeout) -> DownloadResult:
        temporary: Path | None = None
        try:
            with client.http.stream(
                "GET", url, timeout=timeout, headers=HEADERS
            ) as response:
                client.observe(response)
                writer = _Writer(
                    transfer, _expected(response, policy.max_file_size_bytes)
                )
                with NamedTemporaryFile(
                    "wb", dir=target.parent, delete=False
                ) as stream:
                    temporary = Path(stream.name)
                    for chunk in response.iter_bytes(policy.chunk_size):
                        writer.write(stream, chunk)
                        writer.notify()
                digest = writer.finish()
            _publish(temporary, target, policy.overwrite)
            client.metrics["bytes_downloaded"] += writer.count
            return _result(
                transfer, response, writer, target, attempt, digest, client.execution_id
            )
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    try:
        target = _destination(directory, filename, policy.overwrite)
        return client.execute("GET", operation)
    except OSError as error:
        raise DownloadFailure("Could not write or publish the download.") from error


async def _write_chunk(writer: _Writer, stream: _Writable, chunk: bytes) -> None:
    # The file must stay open until an in-flight thread finishes using it.
    task = asyncio.create_task(asyncio.to_thread(writer.write, stream, chunk))
    try:
        await asyncio.shield(task)
    except asyncio.CancelledError:
        settled = asyncio.gather(task, return_exceptions=True)
        while not settled.done():
            try:
                await asyncio.shield(settled)
            except asyncio.CancelledError:
                continue
        raise


async def async_download(
    client: AsyncResilientHttpClient,
    path: str,
    filename: str,
    *,
    directory: Path,
    checksum: str | None = None,
    progress: Callable[[Progress], None] | None = None,
) -> DownloadResult:
    """Stream with async reads and offload writes without leaking on cancellation."""
    policy = client.settings.streaming
    transfer = _Transfer(policy, checksum, progress, client.clock)
    url = client.url(path)

    async def operation(attempt: int, timeout: httpx.Timeout) -> DownloadResult:
        temporary: Path | None = None
        try:
            async with client.http.stream(
                "GET", url, timeout=timeout, headers=HEADERS
            ) as response:
                client.observe(response)
                writer = _Writer(
                    transfer, _expected(response, policy.max_file_size_bytes)
                )
                with NamedTemporaryFile(
                    "wb", dir=target.parent, delete=False
                ) as stream:
                    temporary = Path(stream.name)
                    async for chunk in response.aiter_bytes(policy.chunk_size):
                        await _write_chunk(writer, stream, chunk)
                        writer.notify()
                digest = writer.finish()
            _publish(temporary, target, policy.overwrite)
            client.metrics["bytes_downloaded"] += writer.count
            return _result(
                transfer, response, writer, target, attempt, digest, client.execution_id
            )
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    try:
        target = _destination(directory, filename, policy.overwrite)
        return await client.execute("GET", operation)
    except OSError as error:
        raise DownloadFailure("Could not write or publish the download.") from error
