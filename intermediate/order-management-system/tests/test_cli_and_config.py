import json
import runpy
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config

from order_management.config import load_settings
from order_management.exceptions import ConfigurationError
from order_management.main import main

pytestmark = [pytest.mark.regression]

INI = Path(__file__).resolve().parents[1] / "alembic.ini"
ITEMS = INI.parent / "data/items.json"


@pytest.mark.parametrize(
    "change",
    [
        {"DATABASE_URL": ""},
        {"DATABASE_URL": "invalid"},
        {"DATABASE_URL": "mysql://example.invalid/oms"},
        {"DATABASE_URL": "postgresql+psycopg://localhost"},
        {"DB_POOL_SIZE": "zero"},
        {"DB_POOL_SIZE": "0"},
        {"DB_MAX_OVERFLOW": "-1"},
        {"DB_ECHO": "yes"},
        {"LOG_LEVEL": "SCREAM"},
    ],
)
def test_configuration_rejects_invalid_values(change: dict[str, str]) -> None:
    with pytest.raises(ConfigurationError):
        load_settings(change)


def test_configuration_is_safe_and_typed() -> None:
    settings = load_settings(
        {
            "DATABASE_URL": "postgresql+psycopg://demo:secret@localhost/oms",
            "DB_ECHO": "true",
            "DB_POOL_SIZE": "8",
            "DB_MAX_OVERFLOW": "0",
            "LOG_LEVEL": "debug",
        }
    )
    assert settings.echo and settings.pool_size == 8 and settings.max_overflow == 0
    assert settings.log_level == "DEBUG" and "secret" not in repr(settings)
    assert load_settings({}).database_url.drivername == "sqlite+pysqlite"


@pytest.fixture
def cli_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'cli.db'}")
    command.upgrade(Config(str(INI)), "head")


def test_all_cli_commands_and_seed(
    cli_db: None, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        main(
            [
                "users",
                "create",
                "--email",
                "cli@example.com",
                "--first-name",
                "Cli",
                "--last-name",
                "Demo",
            ]
        )
        == 0
    )
    user = json.loads(capsys.readouterr().out)
    uid = user["id"]
    assert main(["users", "list", "--active"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["id"] == uid
    assert main(["users", "get", uid]) == 0
    assert (
        main(
            [
                "users",
                "update",
                uid,
                "--email",
                "cli2@example.com",
                "--first-name",
                "Cli",
                "--last-name",
                "Edit",
            ]
        )
        == 0
    )
    assert main(["users", "deactivate", uid]) == 0
    assert main(["users", "activate", uid]) == 0
    capsys.readouterr()
    args = ["orders", "create", "--user-id", uid, "--items-file", str(ITEMS)]
    assert main(args) == 0
    order = json.loads(capsys.readouterr().out)
    assert order["total"] == "250.00" and order["total_units"] == 3
    oid = order["id"]
    assert main(["orders", "get", oid]) == 0
    assert main(["orders", "list", "--user-id", uid, "--status", "pending"]) == 0
    assert main(["orders", "delete", oid]) == 0
    assert main(["orders", "get", oid]) == 3
    capsys.readouterr()
    assert main(args) == 0
    remaining = json.loads(capsys.readouterr().out)
    assert main(["orders", "advance", remaining["id"], "confirmed"]) == 0
    for report in (
        "orders-by-status",
        "orders-by-user",
        "top-products",
        "units",
        "totals-by-currency",
    ):
        assert main(["reports", report]) == 0
    capsys.readouterr()
    assert main(["seed"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "users_created": 2,
        "orders_created": 3,
    }
    assert main(["seed"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "users_created": 0,
        "orders_created": 0,
    }
    assert main(["users", "delete", uid]) == 2
    assert main(["users", "get", str(uuid4())]) == 3
    capsys.readouterr()
    assert (
        main(
            [
                "users",
                "create",
                "--email",
                "free@example.com",
                "--first-name",
                "No",
                "--last-name",
                "Orders",
            ]
        )
        == 0
    )
    free = json.loads(capsys.readouterr().out)
    assert main(["users", "delete", free["id"]]) == 0


@pytest.mark.parametrize(
    "body",
    [
        None,
        "{",
        "{}",
        "[42]",
        '[{"product_id":"P","product_name":"P","quantity":true,"unit_price":"1"}]',
        '[{"product_id":"P","product_name":"P","quantity":1,"unit_price":"bad"}]',
    ],
)
def test_bad_items_file(cli_db: None, tmp_path: Path, body: str | None) -> None:
    path = tmp_path / "invalid.json"
    if body is not None:
        path.write_text(body)
    assert (
        main(["orders", "create", "--user-id", str(uuid4()), "--items-file", str(path)])
        == 2
    )


def test_cli_errors_and_entry_point(
    cli_db: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    package = "order_management"
    with pytest.raises(SystemExit) as error:
        main(["users", "get", "bad"])
    assert error.value.code == 2
    monkeypatch.setattr("sys.argv", [package, "users", "list"])
    with pytest.raises(SystemExit) as error:
        runpy.run_module(package, run_name="__main__")
    assert error.value.code == 0
    assert json.loads(capsys.readouterr().out) == []
    monkeypatch.setattr(
        f"{package}.main.make_engine",
        lambda _: (_ for _ in ()).throw(KeyboardInterrupt),
    )
    assert main(["users", "list"]) == 130


def test_cli_storage_failure_and_recovery(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'empty.db'}")
    assert main(["users", "list"]) == 4
    assert "Could not read" in capsys.readouterr().err
    command.upgrade(Config(str(INI)), "head")
    assert main(["users", "list"]) == 0
