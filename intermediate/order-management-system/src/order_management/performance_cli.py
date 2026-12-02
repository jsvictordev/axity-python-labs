"""Inventory and benchmark commands for the existing OMS parser."""

from __future__ import annotations

import argparse
import asyncio
import os
from concurrent.futures import BrokenExecutor
from functools import partial
from pstats import SortKey

import httpx
from pydantic import ValidationError as SettingsError

from .analytics import WORKLOADS
from .exceptions import ValidationError
from .inventory.clients import open_async_inventory_client, open_inventory_client
from .inventory.fetch import AsyncInventoryFetcher, fetch_sync
from .inventory.models import InventoryRequest
from .inventory.settings import AnalyticsSettings, InventorySettings
from .performance import (
    benchmark_cpu,
    benchmark_io,
    benchmark_micro,
    lock_demo,
    profile_analytics,
)


def bounded(maximum: int, value: str) -> int:
    number = int(value)
    if not 1 <= number <= maximum:
        raise argparse.ArgumentTypeError(f"Use an integer between 1 and {maximum}.")
    return number


def add_commands(root: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    inventory = root.add_parser("inventory").add_subparsers(
        dest="action", required=True
    )
    inventory.add_parser("check").add_argument("--order-id", required=True, type=_uuid)
    demo = root.add_parser("concurrency").add_subparsers(dest="action", required=True)
    demo.add_parser("demo").add_argument(
        "--workers", type=partial(bounded, 16), default=4
    )
    fetch = demo.add_parser("fetch")
    fetch.add_argument(
        "--strategy", choices=("sequential", "threads", "async"), required=True
    )
    fetch.add_argument("--products", type=partial(bounded, 200), default=10)
    fetch.add_argument(
        "--workers",
        "--concurrency",
        dest="concurrency",
        type=partial(bounded, 64),
        default=5,
    )
    benchmark = root.add_parser("benchmark").add_subparsers(
        dest="action", required=True
    )
    io = benchmark.add_parser("io")
    io.add_argument("--products", type=partial(bounded, 200), default=25)
    io.add_argument("--concurrency", type=partial(bounded, 32), default=5)
    io.add_argument("--repetitions", type=partial(bounded, 10), default=3)
    cpu = benchmark.add_parser("cpu")
    cpu.add_argument("--size", choices=WORKLOADS, default="medium")
    cpu.add_argument("--workers", type=partial(bounded, 16), default=2)
    cpu.add_argument("--batch-size", type=partial(bounded, 48_000), default=400)
    cpu.add_argument("--repetitions", type=partial(bounded, 10), default=3)
    benchmark.add_parser("micro")
    profile = root.add_parser("profile").add_subparsers(dest="action", required=True)
    analytics = profile.add_parser("analytics")
    analytics.add_argument("--size", choices=WORKLOADS, default="medium")
    analytics.add_argument(
        "--sort", choices=("cumulative", "time", "calls"), default="cumulative"
    )


def _uuid(value: str) -> str:
    from uuid import UUID

    return str(UUID(value))


def _check_inventory(order_id: str) -> object:
    token = os.environ.get("OMS_ACCESS_TOKEN")
    if not token:
        raise ValidationError(
            "Set OMS_ACCESS_TOKEN to an access token issued by the OMS."
        )
    base = httpx.URL(os.environ.get("OMS_API_BASE_URL", "http://127.0.0.1:8000"))
    if (
        not base.host
        or base.userinfo
        or base.query
        or base.fragment
        or not (
            base.scheme == "https"
            or (
                base.scheme == "http" and base.host in {"localhost", "127.0.0.1", "::1"}
            )
        )
    ):
        raise ValidationError("Use an HTTPS OMS URL or HTTP on loopback.")
    with httpx.Client(base_url=base, timeout=130, trust_env=False) as client:
        response = client.get(
            f"api/v1/orders/{order_id}/inventory",
            headers={"Authorization": f"Bearer {token}"},
        )
        return response.raise_for_status().json()


def _fetch(args: argparse.Namespace) -> list[dict[str, object]]:
    settings = InventorySettings()
    if args.strategy != "sequential":
        # Validate the requested concurrency against the configured connection pool.
        data = settings.model_dump()
        data["max_concurrency"] = args.concurrency
        settings = InventorySettings.model_validate(data)
    items = tuple(
        InventoryRequest(f"PROD-{index:03}", 1) for index in range(1, args.products + 1)
    )

    async def fetch_async() -> list[dict[str, object]]:
        async with open_async_inventory_client(settings) as client:
            results = await AsyncInventoryFetcher(client).fetch(items)
            return [item.model_dump(mode="json") for item in results]

    if args.strategy == "async":
        return asyncio.run(fetch_async())
    with open_inventory_client(settings) as client:
        workers = 1 if args.strategy == "sequential" else args.concurrency
        return [
            item.model_dump(mode="json")
            for item in fetch_sync(
                items, client, workers=workers, threaded=args.strategy == "threads"
            )
        ]


def dispatch(args: argparse.Namespace) -> object:
    try:
        if args.command == "inventory":
            return _check_inventory(args.order_id)
        if args.command == "concurrency":
            return lock_demo(args.workers) if args.action == "demo" else _fetch(args)
        if args.command == "profile":
            return profile_analytics(args.size, SortKey(args.sort))
        if args.action == "io":
            return benchmark_io(args.products, args.concurrency, args.repetitions)
        if args.action == "micro":
            return benchmark_micro()
        if args.workers > AnalyticsSettings().max_workers:
            raise ValidationError("Workers exceed ANALYTICS_MAX_WORKERS.")
        return benchmark_cpu(args.size, args.workers, args.repetitions, args.batch_size)
    except httpx.HTTPStatusError as error:
        raise ValidationError(
            f"The OMS API returned HTTP {error.response.status_code}."
        ) from error
    except (httpx.RequestError, httpx.InvalidURL) as error:
        raise ValidationError("Could not contact the configured OMS API.") from error
    except SettingsError as error:
        raise ValidationError(
            "Invalid inventory or analytics configuration."
        ) from error
    except (OSError, BrokenExecutor) as error:
        raise ValidationError("The local benchmark could not finish.") from error
