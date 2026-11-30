"""Administration of an explicitly selected local Smocker instance."""

import argparse
import json
import os
import sys
from pathlib import Path

import httpx
import yaml

from .config import ConfigurationError, load_settings

MARKER = "axity-lab-07-01"
ORDER = (
    "products",
    "inventory",
    "pagination",
    "errors",
    "timeouts",
    "retries",
    "downloads",
)


def register(client: httpx.Client, directory: Path) -> int:
    """Register one session only on an empty local admin instance."""
    response = client.get("/mocks")
    response.raise_for_status()
    if response.json() not in ([], None):
        raise ConfigurationError(
            "Admin instance already contains mocks. Verify ownership before resetting."
        )
    mocks: list[object] = []
    for name in ORDER:
        document: object = yaml.safe_load(
            (directory / f"{name}.yaml").read_text(encoding="utf-8")
        )
        if not isinstance(document, list):
            raise ConfigurationError("Each mock document must be a list.")
        mocks.extend(document)
    response = client.post(
        "/mocks",
        params={"session": MARKER},
        content=yaml.safe_dump(mocks),
        headers={"Content-Type": "application/x-yaml"},
    )
    response.raise_for_status()
    return len(mocks)


def reset(client: httpx.Client) -> None:
    """Reset only a named lab session on an otherwise unused instance."""
    response = client.get("/sessions")
    response.raise_for_status()
    sessions: object = response.json()
    if not isinstance(sessions, list):
        raise ConfigurationError("Smocker session metadata is invalid.")
    verified = False
    for session in sessions:
        if not isinstance(session, dict):
            raise ConfigurationError("Smocker session metadata is invalid.")
        if session.get("name") == MARKER:
            verified |= any(
                isinstance(mock, dict)
                and isinstance(mock.get("response"), dict)
                and '"service": "axity-lab-07-01"'
                in str(mock["response"].get("body", ""))
                for mock in session.get("mocks") or []
            )
        elif session.get("mocks") or session.get("history"):
            raise ConfigurationError(
                "Unrelated Smocker session detected. Reset refused."
            )
    if not verified:
        raise ConfigurationError("Smocker instance identity could not be verified.")
    client.post("/reset").raise_for_status()


def admin_main(default: str, directory: Path) -> int:
    """Register, inspect, or reset mock data without following redirects."""
    parser = argparse.ArgumentParser(
        description="Manage the dedicated local Smocker lab."
    )
    parser.add_argument(
        "action",
        choices=("register", "mocks", "history", "reset"),
        nargs="?",
        default=default,
    )
    parser.add_argument("--admin-url")
    parser.add_argument("--config", type=Path)
    try:
        args = parser.parse_args()
        default_path = Path("config/application.yaml")
        path = args.config or (default_path if default_path.is_file() else None)
        base = load_settings(path, os.environ, {"ADMIN_URL": args.admin_url}).admin_url
        with httpx.Client(
            base_url=base, timeout=5.0, trust_env=False, follow_redirects=False
        ) as client:
            if args.action == "register":
                print(f"Registered {register(client, directory)} mocks.")
            elif args.action == "reset":
                reset(client)
                print("Lab mocks and history reset.")
            else:
                response = client.get(f"/{args.action}")
                response.raise_for_status()
                print(json.dumps(response.json(), indent=2))
    except (httpx.HTTPError, ValueError, OSError, yaml.YAMLError) as error:
        print(f"Smocker operation failed: {type(error).__name__}", file=sys.stderr)
        return 1
    return 0
