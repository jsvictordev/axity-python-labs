"""Interactive validation, mapping, JSON, and schema demonstrations."""

import json
import sys
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .domain.exceptions import DomainError
from .examples import AliasExample, DataQuantity, strict_example
from .exceptions import ExportPathError
from .mappers import order_in_to_entity, order_to_out
from .schemas.customer import CustomerIn
from .schemas.order_in import OrderIn
from .schemas.order_item import OrderItemIn
from .schemas.order_out import OrderOut
from .serialization import (
    dump_json,
    dump_model,
    export_json,
    json_schema,
    load_order,
    validation_report,
)

LAB_ROOT = Path(__file__).resolve().parents[2]
MENU = """
AXITY PYTHON LABS · Order Validation with Pydantic
1. Validate a valid order
2. Validate an invalid order
3. Load order from JSON file
4. Convert OrderIn to domain entity
5. Convert domain entity to OrderOut
6. Serialize order to dictionary
7. Serialize order to JSON
8. Export order to JSON file
9. Display JSON Schema
10. Demonstrate strict mode
11. Demonstrate aliases
12. Display validation errors
13. Compare dataclasses, attrs and Pydantic
0. Exit
"""
SCHEMAS: dict[str, type[BaseModel]] = {
    "customer": CustomerIn,
    "item": OrderItemIn,
    "input": OrderIn,
    "output": OrderOut,
}


def _show_error(error: ValidationError) -> None:
    count, _, report = validation_report(error)
    print(f"Validation errors ({count}):")
    print(report)


def _show_schema() -> None:
    name = input("Schema (customer, item, input, output): ").strip().lower()
    model = SCHEMAS.get(name)
    if model is None:
        print("Unknown schema.")
        return
    print(json.dumps(json_schema(model, serialization=name == "output"), indent=2))


def _export(order: OrderOut) -> None:
    path = (LAB_ROOT / input("New JSON file path: ").strip()).resolve()
    if not path.is_relative_to(LAB_ROOT):
        raise ExportPathError("The export file must be inside this lab.")
    export_json(order, path)
    print(f"Exported: {path.name}")


def main() -> int:
    """Run the menu, retaining the most recent valid request."""
    try:
        current = load_order(LAB_ROOT / "data" / "valid_order.json")
        entity = None
        while True:
            print(MENU)
            try:
                match input("Select an option: ").strip():
                    case "0":
                        print("Goodbye.")
                        return 0
                    case "1":
                        current = load_order(LAB_ROOT / "data" / "valid_order.json")
                        entity = None
                        print("Valid order:", len(current.items), "items")
                    case "2" | "12":
                        load_order(LAB_ROOT / "data" / "invalid_order.json")
                    case "3":
                        current = load_order(Path(input("JSON file path: ").strip()))
                        entity = None
                        print("Loaded valid order:", len(current.items), "items")
                    case "4" | "5" | "6" | "7" | "8" as option:
                        if entity is None:
                            entity = order_in_to_entity(current)
                        if option == "4":
                            print("Domain order:", entity)
                            continue
                        output = order_to_out(entity)
                        match option:
                            case "5":
                                print("OrderOut:", output.display_total)
                            case "6":
                                print("Python dictionary:", dump_model(output))
                                print(
                                    "JSON-compatible dictionary:",
                                    dump_model(output, json_compatible=True),
                                )
                            case "7":
                                print(dump_json(output))
                            case _:
                                _export(output)
                    case "9":
                        _show_schema()
                    case "10":
                        quantity, error = strict_example()
                        print(f"Flexible quantity: {quantity}. Strict error: {error}")
                    case "11":
                        model = AliasExample.model_validate(
                            {"productId": "PROD-001", "unitPrice": "2.50"}
                        )
                        print(dump_json(model, by_alias=True))
                    case "13":
                        print("Dataclass:", DataQuantity("2"))  # type: ignore[arg-type]
                        print("attrs: a configured converter can normalize the value.")
                        print("Pydantic: validates and serializes the input contract.")
                    case _:
                        print("Invalid option.")
            except ValidationError as error:
                _show_error(error)
            except (DomainError, ExportPathError) as error:
                print(f"Error: {error}")
            except (OSError, UnicodeError) as error:
                print(f"File error: {error}")
    except ValidationError as error:
        _show_error(error)
        return 1
    except (OSError, UnicodeError) as error:
        print(f"File error: {error}")
        return 1
    except EOFError:
        print("\nEnd of input. Goodbye.")
        return 0
    except KeyboardInterrupt:
        print("\nInterrupted. Goodbye.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
