"""Manage mocks in the dedicated loopback Smocker instance."""

from pathlib import Path

from lab_07_01_resilient_http_client.smocker import admin_main

MOCKS = Path(__file__).resolve().parents[1] / "infrastructure/smocker/mocks"

if __name__ == "__main__":
    raise SystemExit(admin_main("register", MOCKS))
