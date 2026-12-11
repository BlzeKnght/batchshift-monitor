"""Bounded CSV ingestion shared by uploaded and packaged datasets."""

import csv
import io
from dataclasses import dataclass

MAX_BYTES = 1_048_576
MAX_ROWS = 10_000
MAX_COLUMNS = 64
MAX_CELL = 256


class InputError(ValueError):
    """A problem a caller can correct in a comparison request."""


@dataclass(frozen=True)
class Batch:
    columns: dict[str, list[str]]
    rows: int


def parse_csv(text: str) -> Batch:
    """Read UTF-8 CSV text, trim surrounding whitespace and preserve column order."""
    if not isinstance(text, str):
        raise InputError("Each batch must be CSV text.")
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise InputError("CSV text must be valid UTF-8.") from exc
    if size > MAX_BYTES:
        raise InputError("Each CSV must fit within 1 MiB.")
    if "\x00" in text:
        raise InputError("CSV text contains a null character.")

    reader = csv.reader(
        io.StringIO(text.removeprefix("\ufeff"), newline=""), strict=True
    )
    try:
        names = [name.strip() for name in next(reader, [])]
        if not 1 <= len(names) <= MAX_COLUMNS:
            raise InputError(f"Provide between 1 and {MAX_COLUMNS} columns.")
        if any(not name or len(name) > 64 or not name.isprintable() for name in names):
            raise InputError("Use printable column names of 1 to 64 characters.")
        if len(set(names)) != len(names):
            raise InputError("Column names must be unique.")
        columns: dict[str, list[str]] = {name: [] for name in names}
        count = 0
        for row in reader:
            if not row:
                continue
            count += 1
            if count > MAX_ROWS:
                raise InputError(f"Each CSV may contain at most {MAX_ROWS} rows.")
            if len(row) != len(names):
                raise InputError(
                    f"Record {count} has a different width than the header."
                )
            for name, value in zip(names, row, strict=True):
                if len(value) > MAX_CELL:
                    raise InputError(
                        f"A value in record {count} exceeds {MAX_CELL} characters."
                    )
                columns[name].append(value.strip())
    except csv.Error as exc:
        raise InputError("Malformed CSV. Check quoting and field lengths.") from exc
    if not count:
        raise InputError("Each CSV needs a header and at least one data record.")
    return Batch(columns, count)
