"""Small equivalent GET and streaming operations using alternative libraries."""

import asyncio
from hashlib import sha256

import aiohttp
import requests

from .client import endpoint
from .config import Settings
from .errors import ConnectionFailure, DownloadTooLarge, HttpFailure, RequestTimeout

CATALOG = "/api/v1/downloads/catalog.csv"
PRODUCT = "/api/v1/products/PROD-001"


def requests_example(settings: Settings) -> dict[str, object]:
    timeout = (settings.http.timeout.connect, settings.http.timeout.read)
    base = settings.http.base_url
    try:
        with requests.Session() as session:
            session.trust_env = False
            session.verify = settings.http.verify_tls
            options = {"Accept": "application/json"}
            response = session.get(
                endpoint(base, PRODUCT),
                headers=options,
                params={"view": "detail"},
                timeout=timeout,
                allow_redirects=False,
            )
            response.raise_for_status()
            if not 200 <= response.status_code < 300:
                raise HttpFailure(response.status_code)
            product = response.json()
            with session.get(
                endpoint(base, CATALOG),
                timeout=timeout,
                stream=True,
                allow_redirects=False,
            ) as file:
                file.raise_for_status()
                if not 200 <= file.status_code < 300:
                    raise HttpFailure(file.status_code)
                digest = sha256()
                count = 0
                for chunk in file.iter_content(settings.streaming.chunk_size):
                    count += len(chunk)
                    if count > settings.streaming.max_file_size_bytes:
                        raise DownloadTooLarge("Comparison download exceeds limit.")
                    digest.update(chunk)
                return {
                    "product": product,
                    "bytes": count,
                    "sha256": digest.hexdigest(),
                }
    except requests.Timeout as error:
        raise RequestTimeout("Requests comparison timed out.") from error
    except requests.HTTPError as error:
        assert error.response is not None
        raise HttpFailure(error.response.status_code) from error
    except requests.RequestException as error:
        raise ConnectionFailure("Requests comparison failed.") from error


async def aiohttp_example(settings: Settings) -> dict[str, object]:
    base = settings.http.base_url
    timeout = aiohttp.ClientTimeout(
        total=settings.retry.max_elapsed_seconds,
        sock_connect=settings.http.timeout.connect,
        sock_read=settings.http.timeout.read,
    )
    try:
        async with aiohttp.ClientSession(timeout=timeout, trust_env=False) as session:

            async def get_product() -> object:
                async with session.get(
                    endpoint(base, PRODUCT),
                    ssl=settings.http.verify_tls,
                    allow_redirects=False,
                ) as response:
                    response.raise_for_status()
                    if response.status >= 300:
                        raise HttpFailure(response.status)
                    payload: object = await response.json()
                    return payload

            async def get_file() -> tuple[int, str]:
                async with session.get(
                    endpoint(base, CATALOG),
                    ssl=settings.http.verify_tls,
                    allow_redirects=False,
                ) as response:
                    response.raise_for_status()
                    if response.status >= 300:
                        raise HttpFailure(response.status)
                    digest = sha256()
                    count = 0
                    async for chunk in response.content.iter_chunked(
                        settings.streaming.chunk_size
                    ):
                        count += len(chunk)
                        if count > settings.streaming.max_file_size_bytes:
                            raise DownloadTooLarge("Comparison download exceeds limit.")
                        digest.update(chunk)
                    return count, digest.hexdigest()

            product_task = asyncio.create_task(get_product())
            file_task = asyncio.create_task(get_file())
            try:
                product, (count, digest) = await asyncio.gather(product_task, file_task)
            finally:
                for task in (product_task, file_task):
                    if not task.done():
                        task.cancel()
                await asyncio.gather(product_task, file_task, return_exceptions=True)
            return {"product": product, "bytes": count, "sha256": digest}
    except TimeoutError as error:
        raise RequestTimeout("Aiohttp comparison timed out.") from error
    except aiohttp.ClientResponseError as error:
        raise HttpFailure(error.status) from error
    except aiohttp.ClientError as error:
        raise ConnectionFailure("Aiohttp comparison failed.") from error
