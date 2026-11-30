"""Stream typed CSV records using the standard Excel dialect."""

import csv
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path

from .config import InputSettings
from .contracts import ErrorCode, RecordError

COLUMNS = (
    "sale_id",
    "order_id",
    "sale_date",
    "timezone",
    "store_id",
    "store_name",
    "product_id",
    "product_name",
    "category",
    "quantity",
    "unit_price",
    "discount_rate",
    "currency",
    "payment_method",
)


@dataclass(frozen=True, slots=True)
class Row:
    record_number: int
    line_number: int
    fields: dict[str, str]
    valid_width: bool


def read_rows(path: Path, settings: InputSettings) -> Generator[Row, None, None]:
    """Yield logical records with the ending physical line number."""
    try:
        with path.open(encoding=settings.encoding, newline="") as stream:
            reader = csv.DictReader(
                stream, dialect="excel", delimiter=settings.delimiter, strict=True
            )
            header = reader.fieldnames
            if header is None:
                raise RecordError(ErrorCode.HEADER, "CSV is empty and has no header.")
            if (
                len(header) != len(set(header))
                or not all(header)
                or set(COLUMNS) - set(header)
                or (not settings.allow_extra_columns and set(header) - set(COLUMNS))
            ):
                raise RecordError(
                    ErrorCode.HEADER, "CSV header does not match the required columns."
                )
            for number, raw in enumerate(reader, start=1):
                data = {
                    name: value
                    for name, value in raw.items()
                    if name in COLUMNS and isinstance(value, str)
                }
                valid_width = None not in raw and all(
                    value is not None for value in raw.values()
                )
                yield Row(number, reader.line_num, data, valid_width)
    except (csv.Error, OSError, UnicodeError) as error:
        raise RecordError(ErrorCode.FILE, "CSV could not be read or parsed.") from error
