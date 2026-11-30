import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import NoReturn

import pytest
from pydantic import ValidationError

from lab_04_02_order_pydantic_models.domain.enums import OrderStatus
from lab_04_02_order_pydantic_models.schemas.order_out import OrderOut
from lab_04_02_order_pydantic_models.serialization import (
    dump_json,
    dump_model,
    export_json,
    load_order,
)


def test_python_and_json_serialization(output: OrderOut) -> None:
    native = dump_model(output)
    assert isinstance(native["total"], Decimal) and isinstance(
        native["created_at"], datetime
    )
    assert native["status"] is OrderStatus.DRAFT
    external = dump_model(output, json_compatible=True, exclude_none=True)
    created_at = external["created_at"]
    assert isinstance(created_at, str) and created_at.endswith("Z")
    assert external["total"] == "296.80"
    items = external["items"]
    assert isinstance(items, list) and isinstance(items[0], dict)
    assert external["status"] == "DRAFT" and items[0]["subtotal"] == "200.00"
    assert json.loads(dump_json(output)) == external
    assert dump_model(output, include={"total"}) == {"total": Decimal("296.80")}
    assert "customer" not in dump_model(output, exclude={"customer"})


@pytest.mark.parametrize(
    ("content", "error"),
    [
        (None, FileNotFoundError),
        (b"\xff", UnicodeDecodeError),
        (b"{", ValidationError),
        (b"{}", ValidationError),
    ],
)
def test_import_failure_types(
    tmp_path: Path, content: bytes | None, error: type[Exception]
) -> None:
    path = tmp_path / "order.json"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises(error):
        load_order(path)


def test_file_permission_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def denied(*args: object, **kwargs: object) -> NoReturn:
        raise PermissionError("denied")

    monkeypatch.setattr(type(tmp_path), "read_text", denied)
    with pytest.raises(PermissionError):
        load_order(tmp_path / "order.json")


def test_export_is_utf8_and_never_replaces_existing_output(
    tmp_path: Path, output: OrderOut
) -> None:
    path = tmp_path / "order.json"
    export_json(output, path)
    raw = path.read_text(encoding="utf-8")
    assert json.loads(raw)["total"] == "296.80"
    with pytest.raises(FileExistsError):
        export_json(output, path)
    assert path.read_text(encoding="utf-8") == raw
