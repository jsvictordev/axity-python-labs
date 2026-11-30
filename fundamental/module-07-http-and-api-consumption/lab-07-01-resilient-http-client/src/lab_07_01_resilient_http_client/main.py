"""Argparse demonstrations of REST, retries, downloads and concurrency."""

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from .client import AsyncResilientHttpClient, ResilientHttpClient
from .comparison import CATALOG, aiohttp_example, requests_example
from .config import ConfigurationError, Settings, load_settings
from .download import Progress, async_download, download
from .errors import ApiError, DownloadFailure
from .observability import configure_logging
from .services import InventoryService, ProductService, products_concurrently


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Consume a REST API and stream safe downloads."
    )
    parser.add_argument("--config", type=Path)
    parser.add_argument("--base-url")
    parser.add_argument("--log-level")
    parser.add_argument("--connect-timeout", type=float)
    parser.add_argument("--read-timeout", type=float)
    parser.add_argument("--max-attempts", type=int)
    parser.add_argument("--output-directory")
    parser.add_argument("--log-file", type=Path, help="Optional rotating JSON log")
    commands = parser.add_subparsers(dest="command", required=True)
    products = commands.add_parser("products").add_subparsers(
        dest="action", required=True
    )
    listing = products.add_parser("list")
    listing.add_argument("--page", type=int, default=1)
    listing.add_argument("--page-size", type=int, default=10)
    listing.add_argument("--max-pages", type=int, default=100)
    listing.add_argument("--all-pages", action="store_true")
    products.add_parser("get").add_argument("identifier")
    inventory = commands.add_parser("inventory").add_subparsers(
        dest="action", required=True
    )
    inventory.add_parser("get").add_argument("identifier")
    for name in ("download", "async-download"):
        transfer = commands.add_parser(name)
        transfer.add_argument("--path", required=True)
        transfer.add_argument("--output", required=True)
        transfer.add_argument("--chunk-size", type=int)
        transfer.add_argument("--sha256")
        transfer.add_argument(
            "--overwrite", action=argparse.BooleanOptionalAction, default=None
        )
        transfer.add_argument("--progress", action="store_true")
    demo = commands.add_parser("demo")
    demo.add_argument(
        "scenario",
        choices=("retry", "timeout", "rate-limit", "server-error", "invalid-json"),
    )
    batch = commands.add_parser("async-demo")
    batch.add_argument("--concurrency", type=int)
    batch.add_argument("--sequential", action="store_true")
    batch.add_argument(
        "identifiers", nargs="*", default=["PROD-001", "PROD-002", "UNKNOWN"]
    )
    commands.add_parser("compare")
    commands.add_parser("show-config")
    return parser


def _settings(args: argparse.Namespace) -> Settings:
    default = Path("config/application.yaml")
    settings = load_settings(
        args.config or (default if default.is_file() else None),
        os.environ,
        {
            key.upper(): getattr(args, key)
            for key in (
                "base_url",
                "log_level",
                "connect_timeout",
                "read_timeout",
                "max_attempts",
                "output_directory",
            )
        },
    )
    raw = settings.model_dump()
    for name in ("overwrite", "chunk_size"):
        if (value := getattr(args, name, None)) is not None:
            raw["streaming"][name] = value
    if (concurrency := getattr(args, "concurrency", None)) is not None:
        raw["max_concurrency"] = concurrency
    try:
        return Settings.model_validate(raw)
    except ValueError as error:
        raise ConfigurationError(
            "Invalid streaming or concurrency configuration."
        ) from error


def _show_progress(progress: Progress) -> None:
    percentage = f" ({progress.percent:.1f}%)" if progress.percent is not None else ""
    eta = (
        f", ETA {progress.remaining_seconds:.2f}s"
        if progress.remaining_seconds is not None
        else ""
    )
    print(
        f"{progress.bytes_written} bytes{percentage}, "
        f"{progress.bytes_per_second:.0f} B/s, {progress.elapsed_seconds:.2f}s{eta}",
        file=sys.stderr,
    )


async def _async_command(args: argparse.Namespace, settings: Settings) -> object:
    async with AsyncResilientHttpClient(settings) as client:
        if args.command == "async-download":
            return asdict(
                await async_download(
                    client,
                    args.path,
                    args.output,
                    directory=Path(settings.streaming.output_directory),
                    checksum=args.sha256,
                    progress=_show_progress if args.progress else None,
                )
            )
        outcome = await products_concurrently(
            client,
            args.identifiers,
            concurrency=1 if args.sequential else settings.max_concurrency,
        )
        return [
            (
                {"error": str(item), "code": item.exit_code}
                if isinstance(item, ApiError)
                else asdict(item)
            )
            for item in outcome
        ]


def _sync_command(args: argparse.Namespace, settings: Settings) -> object:
    with ResilientHttpClient(settings) as client:
        if args.command == "products":
            service = ProductService(client)
            if args.action == "get":
                return asdict(service.get_product(args.identifier))
            if args.all_pages:
                if args.page != 1:
                    raise ConfigurationError(
                        "All-pages traversal must begin at page 1."
                    )
                return [
                    asdict(item)
                    for item in service.iter_products(args.page_size, args.max_pages)
                ]
            return asdict(service.list_products(args.page, args.page_size))
        if args.command == "inventory":
            return asdict(InventoryService(client).get_inventory(args.identifier))
        if args.command == "demo":
            scenario = {"retry": "retry-success", "timeout": "slow"}.get(
                args.scenario, args.scenario
            )
            return client.get_json(f"/api/v1/scenarios/{scenario}")
        if args.command == "download":
            return asdict(
                download(
                    client,
                    args.path,
                    args.output,
                    directory=Path(settings.streaming.output_directory),
                    checksum=args.sha256,
                    progress=_show_progress if args.progress else None,
                )
            )
        with TemporaryDirectory() as temp:
            transferred = download(client, CATALOG, "catalog.csv", directory=Path(temp))
        return {
            "httpx": {
                "product": client.get_json("/api/v1/products/PROD-001"),
                "bytes": transferred.bytes_written,
                "sha256": transferred.sha256,
            },
            "requests": requests_example(settings),
            "aiohttp": asyncio.run(aiohttp_example(settings)),
        }


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command with stable exit codes."""
    args = _parser().parse_args(argv)
    try:
        settings = _settings(args)
        configure_logging(settings.log_level, args.log_file)
        if args.command == "show-config":
            result: object = settings.model_dump()
        elif args.command in ("async-demo", "async-download"):
            result = asyncio.run(_async_command(args, settings))
        else:
            result = _sync_command(args, settings)
        print(json.dumps(result, default=str, ensure_ascii=False, indent=2))
        return 0
    except ConfigurationError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 3
    except (ApiError, OSError) as error:
        expected = (
            error
            if isinstance(error, ApiError)
            else DownloadFailure("Local I/O failed.")
        )
        print(str(expected), file=sys.stderr)
        return expected.exit_code
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
