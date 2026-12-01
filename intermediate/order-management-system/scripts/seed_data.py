"""Insert the fictional OMS examples into a migrated database."""

from order_management.main import main

if __name__ == "__main__":
    raise SystemExit(main(["seed"]))
