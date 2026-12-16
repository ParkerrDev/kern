"""Compact rectangular data for Kern's experimental forms frontend."""
import json
import re
import sqlite3
from dataclasses import dataclass, field

Cell = int | str | bytes | float | None
# Limits of the text forms: table text, JSON and CSV.
MAX_BYTES = 8 << 20
MAX_ROWS = 65536
MAX_COLUMNS = 64
MAX_CELLS = 1 << 18
# A table in memory or in KTB1 storage may be larger than its text forms,
# up to the cells the native reader holds for one table.
MAX_STORED_CELLS = 6291456
NAME = re.compile(r"[a-z][a-z0-9_]{0,63}")
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*")
NUMBER = re.compile(r"0|-?[1-9][0-9]*")
SPACE = re.compile(r"[ \t]+")
BARE = re.compile(r"[^ \t]+")
STRING = json.JSONDecoder()


def _names(columns):
    if not 1 <= len(columns) <= MAX_COLUMNS:
        raise ValueError(f"expected 1 to {MAX_COLUMNS} columns")
    if any(type(name) is not str or not NAME.fullmatch(name) for name in columns):
        raise ValueError("expected lowercase column names of at most 64 characters")
    if len(set(columns)) != len(columns):
        raise ValueError("duplicate column name")


def _text_shape(columns, height):
    if height > MAX_ROWS or height * len(columns) > MAX_CELLS:
        raise ValueError(f"table exceeds {MAX_ROWS} rows or {MAX_CELLS} cells")


def _shape(columns, height):
    _names(columns)
    _text_shape(columns, height)


def _literal(value):
    if type(value) in (bytes, float):
        raise ValueError("bytes and binary64 cells have no table text form")
    if value is None:
        return "~"
    if type(value) is int:
        return str(value)
    if isinstance(value, str) and WORD.fullmatch(value):
        return value
    return json.dumps(value, ensure_ascii=False)


def _expansion_fits(header, cells, text_units):
    # One separator and at most 20 bytes for a signed integer. For text
    # this allowance covers both quotes, plus at most six bytes per scalar.
    return header + 21 * cells + 6 * text_units <= MAX_BYTES


def _check_expansion(header, columns, rows):
    size = header
    for line, row in enumerate(rows, 2):
        for name, value in zip(columns, row, strict=True):
            # Stored-only cells: hex digits for bytes, the integer allowance for binary64.
            if type(value) is bytes:
                size += 3 + 2 * len(value)
            elif type(value) is float:
                size += 21
            else:
                size += 1 + len(_literal(value).encode("utf-8"))
            if size > MAX_BYTES:
                raise ValueError(f"line {line} column {name} expanded table exceeds {MAX_BYTES} bytes")


def _fits_text(columns, rows, text_units):
    # Whether the text forms can hold a table with valid names. text_units
    # counts either scalars or UTF-8 bytes of text and bytes of bytes cells.
    height = len(rows)
    if height > MAX_ROWS or height * len(columns) > MAX_CELLS:
        return False
    header = len(" ".join(columns))
    if _expansion_fits(header, len(columns) * height, text_units):
        return True
    try:
        _check_expansion(header, columns, rows)
    except ValueError:
        return False
    return True


def _text_form(table):
    if not table.fits_text:
        # Measure exactly to name the limit and the first line past it.
        _text_shape(table.columns, len(table.rows))
        _check_expansion(len(" ".join(table.columns)), table.columns, table.rows)


@dataclass(frozen=True, slots=True)
class Table:
    columns: tuple[str, ...]
    rows: tuple[tuple[Cell, ...], ...]
    types: tuple[str, ...] = field(init=False)
    # Whether table text, JSON and CSV can hold every row.
    fits_text: bool = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        if type(self.columns) is not tuple or type(self.rows) is not tuple:
            raise ValueError("columns and rows must be tuples")
        _names(self.columns)
        width = len(self.columns)
        if len(self.rows) * width > MAX_STORED_CELLS:
            raise ValueError(f"table exceeds {MAX_STORED_CELLS} cells")
        kinds = ["ANY"] * width
        text_units = 0
        for line, row in enumerate(self.rows, 2):
            if type(row) is not tuple or len(row) != width:
                raise ValueError(f"line {line} expected {width} cells")
            for i, value in enumerate(row):
                if value is None:
                    continue
                if type(value) is int:
                    if not -(1 << 63) <= value < (1 << 63):
                        raise ValueError(f"line {line} column {self.columns[i]} exceeds i64")
                    kind = "INTEGER"
                elif type(value) is str:
                    text_units += len(value)
                    if "\0" in value:
                        raise ValueError(f"line {line} column {self.columns[i]} contains NUL")
                    if not value.isascii():
                        try:
                            value.encode("utf-8")
                        except UnicodeEncodeError as exc:
                            raise ValueError(
                                f"line {line} column {self.columns[i]} contains an unpaired surrogate"
                            ) from exc
                    kind = "TEXT"
                elif type(value) is bytes:
                    text_units += len(value)
                    kind = "BYTES"
                elif type(value) is float:
                    kind = "REAL"
                else:
                    where = f"line {line} column {self.columns[i]}"
                    raise ValueError(f"{where} expected an integer, text or null")
                if kinds[i] == "ANY":
                    kinds[i] = kind
                elif kinds[i] != kind:
                    where = f"line {line} column {self.columns[i]}"
                    raise ValueError(f"{where} expected {kinds[i]}, got {kind}")
        object.__setattr__(self, "types", tuple(kinds))
        object.__setattr__(self, "fits_text", _fits_text(self.columns, self.rows, text_units))


def _row(line, number, columns, previous):
    cells = []
    pos = 0
    for i, name in enumerate(columns):
        space = SPACE.match(line, pos)
        if space:
            pos = space.end()
        where = f"line {number} column {name}"
        if pos == len(line):
            raise ValueError(f"{where} missing cell")
        if line[pos] == '"':
            try:
                value, pos = STRING.raw_decode(line, pos)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{where} invalid JSON string") from exc
            if pos < len(line) and line[pos] not in " \t":
                raise ValueError(f"{where} missing separator after string")
        else:
            token = BARE.match(line, pos)
            word, pos = token[0], token.end()
            if word == "^":
                if previous is None:
                    raise ValueError(f"{where} has no previous row")
                value = previous[i]
            elif word == "~":
                value = None
            elif WORD.fullmatch(word):
                value = word
            elif NUMBER.fullmatch(word):
                if len(word) > 20:
                    raise ValueError(f"{where} exceeds i64")
                value = int(word)
            else:
                raise ValueError(f"{where} invalid cell")
        cells.append(value)
    if line[pos:].strip(" \t"):
        raise ValueError(f"line {number} expected {len(columns)} cells")
    return tuple(cells)


def parse(body: str) -> Table:
    if not isinstance(body, str) or len(body) > MAX_BYTES or len(body.encode("utf-8")) > MAX_BYTES:
        raise ValueError(f"expected at most {MAX_BYTES} bytes of UTF-8")
    lines = body.replace("\r\n", "\n").strip(" \t\n").split("\n", MAX_ROWS + 1)
    columns = tuple(SPACE.split(lines[0].rstrip(" \t"), maxsplit=MAX_COLUMNS))
    _shape(columns, len(lines) - 1)
    rows = []
    for number, line in enumerate(lines[1:], 2):
        rows.append(_row(line, number, columns, rows[-1] if rows else None))
    result = Table(columns, tuple(rows))
    _text_form(result)
    return result


def encode(table: Table) -> str:
    _text_form(table)
    lines = [" ".join(table.columns)]
    previous = None
    for row in table.rows:
        cells = []
        for i, value in enumerate(row):
            text = _literal(value)
            cells.append("^" if previous and value == previous[i] and len(text) > 1 else text)
        lines.append(" ".join(cells))
        previous = row
    return "\n".join(lines)


def _text_only(table, form):
    if "BYTES" in table.types:
        raise ValueError(f"bytes columns have no {form} form")
    _text_form(table)


def to_json(table: Table) -> str:
    _text_only(table, "JSON")
    records = [dict(zip(table.columns, row)) for row in table.rows]
    try:
        return json.dumps(records, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except ValueError as exc:
        raise ValueError("JSON has no infinity or NaN") from exc


def _csv_field(value):
    if value is None:
        return ""
    text = str(value)
    if not text or any(c in text for c in ',\r\n"'):
        return '"' + text.replace('"', '""') + '"'
    return text


def to_csv(table: Table) -> str:
    _text_only(table, "CSV")
    lines = [",".join(table.columns)]
    lines.extend(",".join(map(_csv_field, row)) for row in table.rows)
    # A final single-column NULL needs its own record terminator.
    return "\r\n".join(lines) + "\r\n"


def to_sqlite(table: Table, name: str = "data") -> sqlite3.Connection:
    if type(name) is not str or not NAME.fullmatch(name) or name.startswith("sqlite_"):
        raise ValueError("invalid SQLite table name")
    sql = {"BYTES": "BLOB"}
    columns = ", ".join(f'"{col}" {sql.get(kind, kind)}' for col, kind in zip(table.columns, table.types))
    slots = ",".join("?" for _ in table.columns)
    db = sqlite3.connect(":memory:")
    try:
        with db:
            db.execute(f'CREATE TABLE "{name}" ({columns}) STRICT')
            db.executemany(f'INSERT INTO "{name}" VALUES ({slots})', table.rows)
    except sqlite3.Error:
        db.close()
        raise
    return db
