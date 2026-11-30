"""Pydantic validation, JSON serialization, and file operations."""

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .schemas.order_in import OrderIn


def validate_dict(data: dict, *, strict: bool | None = None) -> OrderIn:
    """Validate a Python dictionary at the order boundary."""
    return OrderIn.model_validate(data, strict=strict)


def validate_json(content: str, *, strict: bool | None = None) -> OrderIn:
    """Parse and validate a JSON request."""
    return OrderIn.model_validate_json(content, strict=strict)


def load_order(path: Path) -> OrderIn:
    """Read a UTF-8 request file and validate its contents."""
    return validate_json(path.read_text(encoding="utf-8"))


def dump_model(model: BaseModel, *, json_compatible: bool = False, **options) -> dict:
    """Return a Python or JSON-compatible dictionary."""
    return model.model_dump(mode="json" if json_compatible else "python", **options)


def dump_json(model: BaseModel, **options) -> str:
    """Serialize a model to pretty JSON."""
    return model.model_dump_json(indent=2, **options)


def export_json(model: BaseModel, path: Path) -> None:
    """Create a UTF-8 JSON file without replacing an existing file."""
    content = dump_json(model)
    with path.open("x", encoding="utf-8") as destination:
        destination.write(content + "\n")


def json_schema(model: type[BaseModel], *, serialization: bool = False) -> dict:
    """Generate the schema of the validation or serialization contract."""
    return model.model_json_schema(
        mode="serialization" if serialization else "validation"
    )


def validation_report(error: ValidationError) -> tuple[int, list[dict], str]:
    """Summarize validation errors without echoing inputs or raw context."""
    errors = []
    for entry in error.errors(
        include_input=False, include_context=False, include_url=False
    ):
        errors.append(
            {
                **entry,
                "msg": {"value_error": "Value violates a validation rule."}.get(
                    entry["type"], entry["msg"]
                ),
            }
        )
    return error.error_count(), errors, json.dumps(errors, indent=2)
