import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from pydantic import TypeAdapter, ValidationError

from conftest import OrderFixture
from lab_04_02_order_pydantic_models.domain.enums import OrderStatus
from lab_04_02_order_pydantic_models.domain.exceptions import DomainError
from lab_04_02_order_pydantic_models.examples import (
    AliasExample,
    FlexibleQuantity,
    StrictQuantity,
    customer_from_attributes,
    strict_example,
)
from lab_04_02_order_pydantic_models.mappers import order_in_to_entity, order_to_out
from lab_04_02_order_pydantic_models.schemas.customer import CustomerIn
from lab_04_02_order_pydantic_models.schemas.order_in import OrderIn
from lab_04_02_order_pydantic_models.schemas.order_item import OrderItemIn
from lab_04_02_order_pydantic_models.schemas.order_out import OrderOut
from lab_04_02_order_pydantic_models.serialization import (
    dump_json,
    json_schema,
    validate_dict,
    validate_json,
    validation_report,
)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("name", " ", "string_too_short"),
        ("name", "n" * 121, "string_too_long"),
        ("id", None, "string_type"),
        ("email", "invalid", "value_error"),
        ("email", None, "string_type"),
        ("extra", True, "extra_forbidden"),
    ],
)
def test_customer_errors(
    payload: OrderFixture, field: str, value: object, code: str
) -> None:
    customer = payload["customer"] | {field: value}
    with pytest.raises(ValidationError) as caught:
        CustomerIn.model_validate(customer)
    assert (caught.value.errors()[0]["loc"], caught.value.errors()[0]["type"]) == (
        (field,),
        code,
    )


def test_customer_required_and_normalized() -> None:
    with pytest.raises(ValidationError) as caught:
        CustomerIn.model_validate({})
    assert {entry["loc"][0] for entry in caught.value.errors()} == {
        "id",
        "name",
        "email",
    }
    customer = CustomerIn(id=" CUST-001 ", name=" Demo ", email="demo@Example.COM")
    assert (customer.id, customer.name, customer.email) == (
        "CUST-001",
        "Demo",
        "demo@example.com",
    )


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("quantity", 0, "greater_than"),
        ("quantity", -2, "greater_than"),
        ("quantity", True, "int_type"),
        ("quantity", "2", "int_type"),
        ("quantity", 2.0, "int_type"),
        ("unit_price", "-1", "greater_than_equal"),
        ("unit_price", "NaN", "finite_number"),
        ("unit_price", "Infinity", "finite_number"),
        ("unit_price", True, "decimal_type"),
        ("unit_price", 0.1, "decimal_string"),
        ("discount_rate", "-0.1", "greater_than_equal"),
        ("discount_rate", "1.1", "less_than_equal"),
        ("currency", "JPY", "literal_error"),
        ("currency", None, "literal_error"),
        ("sku", "", "string_too_short"),
        ("total", 20, "extra_forbidden"),
    ],
)
def test_line_errors_are_structured(
    payload: OrderFixture, field: str, value: object, code: str
) -> None:
    payload["items"][0][field] = value
    with pytest.raises(ValidationError) as caught:
        validate_dict(payload)
    entry = caught.value.errors()[0]
    assert entry["loc"] == ("items", 0, field) and entry["type"] == code


def test_boolean_quantity_stays_invalid_in_flexible_mode(payload: OrderFixture) -> None:
    payload["items"][0]["quantity"] = True
    with pytest.raises(ValidationError) as caught:
        validate_dict(payload, strict=False)
    assert caught.value.errors()[0]["type"] == "int_type"


def test_line_decimals_and_normalization(payload: OrderFixture) -> None:
    line = OrderItemIn.model_validate(
        payload["items"][0]
        | {
            "unit_price": Decimal("0.005"),
            "currency": " mxn ",
            "sku": " SKU ",
        }
    )
    assert line.unit_price == Decimal("0.005")
    assert line.currency == "MXN" and line.sku == "SKU"


@pytest.mark.parametrize(
    "field",
    ["id", "status", "created_at", "updated_at", "total", "subtotal", "tax_amount"],
)
def test_order_creation_rejects_output_fields(
    payload: OrderFixture, field: str
) -> None:
    with pytest.raises(ValidationError) as caught:
        validate_dict(dict(payload) | {field: "test"})
    assert caught.value.errors()[0]["loc"] == (field,)
    assert caught.value.errors()[0]["type"] == "extra_forbidden"


def test_order_defaults_and_nested_contracts(payload: OrderFixture) -> None:
    dto = validate_dict({"customer": payload["customer"], "items": payload["items"]})
    assert isinstance(dto.customer, CustomerIn) and isinstance(dto.items, tuple)
    assert isinstance(dto.items[0], OrderItemIn)
    assert dto.currency == "MXN" and dto.tax_rate == Decimal("0.16")
    assert dto.shipping_cost == Decimal("0.00")
    assert dto.items[1].discount_rate == Decimal("0.00")


@pytest.mark.parametrize(
    ("change", "location", "code"),
    [
        ({"items": []}, ("items",), "too_short"),
        ({"currency": "USD"}, (), "value_error"),
        ({"tax_rate": "1.1"}, ("tax_rate",), "less_than_equal"),
        ({"shipping_cost": -1}, ("shipping_cost",), "greater_than_equal"),
        ({"shipping_cost": 0.15}, ("shipping_cost",), "decimal_string"),
    ],
)
def test_order_cross_validation(
    payload: OrderFixture,
    change: dict[str, object],
    location: tuple[str | int, ...],
    code: str,
) -> None:
    with pytest.raises(ValidationError) as caught:
        validate_dict(dict(payload) | change)
    entry = caught.value.errors()[0]
    assert entry["loc"] == location and entry["type"] == code


def test_validation_report_excludes_inputs_and_raw_context(
    payload: OrderFixture,
) -> None:
    payload["currency"] = "USD"
    with pytest.raises(ValidationError) as caught:
        validate_dict(payload)
    original = json.loads(caught.value.json())
    assert original[0]["ctx"]
    count, entries, report = validation_report(caught.value)
    assert count == 1 and tuple(json.loads(report)[0]["loc"]) == entries[0]["loc"]
    assert entries[0]["type"] == "value_error"
    assert (
        '"input"' not in report
        and '"ctx"' not in report
        and "Demo Customer" not in report
    )


def test_strict_python_and_json(payload: OrderFixture, output: OrderOut) -> None:
    assert strict_example() == (2, "int_type")
    assert FlexibleQuantity.model_validate({"quantity": "2"}).quantity == 2
    assert StrictQuantity.model_validate({"quantity": 2}).quantity == 2
    with pytest.raises(ValidationError):
        FlexibleQuantity.model_validate({"quantity": "2"}, strict=True)
    with pytest.raises(ValidationError) as caught:
        validate_dict(dict(payload) | {"items": tuple(payload["items"])}, strict=True)
    assert ("items", 0, "unit_price") in {item["loc"] for item in caught.value.errors()}
    with pytest.raises(ValidationError) as caught:
        validate_json(json.dumps(payload), strict=True)
    assert ("items", 0, "unit_price") in {item["loc"] for item in caught.value.errors()}
    assert validate_json(json.dumps(payload)).items[0].unit_price == Decimal(100)
    assert strict_example(2) == (2, None)
    for annotation, wire in ((Decimal, "100.00"), (datetime, "2026-01-01T12:00:00Z")):
        adapter: TypeAdapter[Decimal | datetime] = TypeAdapter(annotation)
        assert isinstance(
            adapter.validate_json(json.dumps(wire), strict=True), annotation
        )
        with pytest.raises(ValidationError):
            adapter.validate_python(wire, strict=True)
    assert (
        OrderOut.model_validate_json(
            dump_json(output, exclude_computed_fields=True)
        ).created_at
        == output.created_at
    )


def test_alias_round_trip() -> None:
    external = {"productId": "P1", "unitPrice": "3.25"}
    model = AliasExample.model_validate(external)
    assert model.model_dump() == {"product_id": "P1", "unit_price": Decimal("3.25")}
    assert json.loads(dump_json(model, by_alias=True)) == external
    assert AliasExample.model_validate(model.model_dump()) == model


def test_schema_modes_have_constraints_and_nested_defs() -> None:
    customer_required = json_schema(CustomerIn)["required"]
    assert isinstance(customer_required, list) and "email" in customer_required
    item = json_schema(OrderItemIn)
    item_fields, item_required = item["properties"], item["required"]
    assert (
        isinstance(item_fields, dict)
        and item_fields["quantity"]["exclusiveMinimum"] == 0
    )
    assert isinstance(item_required, list) and "unit_price" in item_required
    incoming = json_schema(OrderIn)
    assert incoming["additionalProperties"] is False
    incoming_fields, definitions = incoming["properties"], incoming["$defs"]
    assert (
        isinstance(incoming_fields, dict) and incoming_fields["items"]["minItems"] == 1
    )
    assert (
        isinstance(definitions, dict)
        and {"CustomerIn", "OrderItemIn"} <= definitions.keys()
    )
    validation_fields = json_schema(OrderOut)["properties"]
    assert (
        isinstance(validation_fields, dict) and "display_total" not in validation_fields
    )
    serialization_fields = json_schema(OrderOut, serialization=True)["properties"]
    assert (
        isinstance(serialization_fields, dict)
        and serialization_fields["display_total"]["readOnly"] is True
    )


def test_mapper_preserves_domain_totals(payload: OrderFixture) -> None:
    dto = validate_dict(payload)
    before = dto.model_dump()
    instant = datetime(2026, 1, 1, 12, tzinfo=UTC)
    time = iter(
        [instant, instant + timedelta(seconds=1), instant + timedelta(seconds=2)]
    )
    order = order_in_to_entity(
        dto, id_factory=lambda: "ORD-injected", clock=time.__next__
    )
    output = order_to_out(order)
    assert output.id == "ORD-injected" and output.status is OrderStatus.DRAFT
    assert output.created_at == instant and output.updated_at == instant + timedelta(
        seconds=2
    )
    assert output.customer == customer_from_attributes(order.customer)
    assert output.item_count == len(output.items) == 2 and output.total_quantity == 3
    assert [
        str(value)
        for value in (
            output.subtotal,
            output.discount_amount,
            output.net_subtotal,
            output.tax_amount,
            output.shipping_cost,
            output.total,
        )
    ] == ["250.00", "20.00", "230.00", "36.80", "30.00", "296.80"]
    assert output.items[0].total == Decimal("180.00")
    assert output.display_total == "296.80 MXN" and dto.model_dump() == before


def test_duplicates_and_domain_errors_propagate(payload: OrderFixture) -> None:
    dto = validate_dict(payload)
    repeated = dto.model_copy(update={"items": (dto.items[0], dto.items[0])})
    order = order_in_to_entity(repeated)
    assert order.id.startswith("ORD-") and order.items[0].quantity == 4
    conflict = dto.items[0].model_copy(update={"unit_price": Decimal(2)})
    invalid = dto.model_copy(update={"items": (dto.items[0], conflict)})
    with pytest.raises(DomainError, match="conflicting terms"):
        order_in_to_entity(invalid)
    with pytest.raises(DomainError):
        order_in_to_entity(dto, id_factory=lambda: "")


def test_structural_dependencies_accept_callable_objects(payload: OrderFixture) -> None:
    instant = datetime(2026, 1, 1, tzinfo=UTC)

    class FixedClock:
        def __call__(self) -> datetime:
            return instant

    class FixedID:
        def __call__(self) -> str:
            return "ORD-STRUCTURAL"

    order = order_in_to_entity(
        validate_dict(payload), id_factory=FixedID(), clock=FixedClock()
    )
    assert order.id == "ORD-STRUCTURAL"
    assert order.created_at == order.updated_at == instant
