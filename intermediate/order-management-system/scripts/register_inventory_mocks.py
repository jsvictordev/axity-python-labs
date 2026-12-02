"""Register OMS fixtures in a clean, loopback-only Smocker instance."""

import argparse
import os
from pathlib import Path
from time import monotonic, sleep

import httpx

FIXTURES = Path(__file__).resolve().parents[1] / "infrastructure/smocker/inventory.yaml"


def register(port: int) -> None:
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", timeout=2, trust_env=False
    ) as client:
        deadline = monotonic() + 15
        while True:
            try:
                response = client.get("/mocks").raise_for_status()
                break
            except httpx.TransportError:
                if monotonic() >= deadline:
                    raise
                sleep(0.2)
        if response.json():
            raise ValueError(
                "Smocker already has mocks. Use a clean dedicated OMS container."
            )
        client.post(
            "/mocks",
            params={"session": "oms-module-11"},
            content=FIXTURES.read_bytes(),
            headers={"Content-Type": "application/x-yaml"},
        ).raise_for_status()
        print("Registered OMS inventory mocks.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port", type=int, default=os.environ.get("SMOCKER_ADMIN_PORT", "18091")
    )
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Use a valid local port.")
    try:
        register(args.port)
    except (ValueError, httpx.HTTPError) as error:
        parser.exit(2, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
