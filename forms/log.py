"""KTL1 change logs: crash-safe transactions over keyed KTB1 tables.

A log starts with the magic KTL1. Each record is one transaction: a 12-byte
header (payload length, payload CRC-32, CRC-32 of those eight bytes) and a
payload of keyed puts and deletes. See log.md for the format and the write,
read and compaction protocols.
"""
from binascii import crc32
from dataclasses import dataclass
from struct import pack, unpack
from typing import NamedTuple

from .table import MAX_COLUMNS, NAME, Cell, Table

MAGIC = b"KTL1"
PUT, DELETE = 1, 2
NULL, INTEGER, TEXT, BYTES, REAL = 0, 1, 2, 6, 7
HEADER = 12
MAX_PAYLOAD = 1 << 24
MAX_CHANGES = 65536


@dataclass(frozen=True, slots=True)
class Put:
    """Insert row, or replace the row with the same first key cells."""
    table: str
    key: int
    row: tuple[Cell, ...]


@dataclass(frozen=True, slots=True)
class Delete:
    """Remove the row whose first len(key) cells equal key, if any."""
    table: str
    key: tuple[Cell, ...]


Change = Put | Delete


class Log(NamedTuple):
    transactions: tuple[tuple[Change, ...], ...]
    valid: int
    torn: bool


def _put(buffer, number):
    while number >= 128:
        buffer.append(128 | (number & 127))
        number >>= 7
    buffer.append(number)


def _cell(buffer, value):
    if value is None:
        buffer.append(NULL)
    elif type(value) is int:
        if not -(1 << 63) <= value < (1 << 63):
            raise ValueError("integer cell exceeds i64")
        buffer.append(INTEGER)
        _put(buffer, ((value << 1) ^ (value >> 63)) & ((1 << 64) - 1))
    elif type(value) is str:
        data = value.encode("utf-8")
        if b"\0" in data:
            raise ValueError("text cell contains NUL")
        buffer.append(TEXT)
        _put(buffer, len(data))
        buffer += data
    elif type(value) is bytes:
        buffer.append(BYTES)
        _put(buffer, len(value))
        buffer += value
    elif type(value) is float:
        buffer.append(REAL)
        buffer += pack("<d", value)
    else:
        raise ValueError("cells are integers, text, bytes, binary64 or null")


def _key_cell(value):
    if value is None or type(value) is float:
        raise ValueError("key cells are integers, text or bytes")


def _name(buffer, table):
    if type(table) is not str or not NAME.fullmatch(table):
        raise ValueError(f"invalid table name {table!r}")
    buffer.append(len(table))
    buffer += table.encode()


def record(changes) -> bytes:
    """Frame one transaction. Write it with a single write, then sync."""
    changes = tuple(changes)
    if not 1 <= len(changes) <= MAX_CHANGES:
        raise ValueError(f"a transaction holds 1 through {MAX_CHANGES} changes")
    body = bytearray()
    _put(body, len(changes))
    for change in changes:
        if type(change) is Put:
            width = len(change.row)
            if type(change.row) is not tuple or not 1 <= change.key <= width <= MAX_COLUMNS:
                raise ValueError("a put needs 1 through 64 cells and at least one key cell")
            body.append(PUT)
            _name(body, change.table)
            body.append(change.key)
            _put(body, width)
            for i, value in enumerate(change.row):
                if i < change.key:
                    _key_cell(value)
                _cell(body, value)
        elif type(change) is Delete:
            if type(change.key) is not tuple or not 1 <= len(change.key) <= MAX_COLUMNS:
                raise ValueError("a delete needs 1 through 64 key cells")
            body.append(DELETE)
            _name(body, change.table)
            body.append(len(change.key))
            for value in change.key:
                _key_cell(value)
                _cell(body, value)
        else:
            raise ValueError("changes are Put or Delete")
    if len(body) > MAX_PAYLOAD:
        raise ValueError(f"a transaction payload exceeds {MAX_PAYLOAD} bytes")
    head = pack("<II", len(body), crc32(body))
    return head + pack("<I", crc32(head)) + bytes(body)


class _Payload:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def byte(self):
        if self.pos >= len(self.data):
            raise ValueError("truncated change")
        self.pos += 1
        return self.data[self.pos - 1]

    def take(self, count):
        if count > len(self.data) - self.pos:
            raise ValueError("truncated change")
        self.pos += count
        return self.data[self.pos - count:self.pos]

    def varint(self):
        value = shift = 0
        while True:
            byte = self.byte()
            if shift == 63 and byte > 1:
                raise ValueError("varint exceeds 64 bits")
            value |= (byte & 127) << shift
            if byte < 128:
                if byte == 0 and shift:
                    raise ValueError("varint is not minimal")
                return value
            shift += 7

    def name(self):
        size = self.byte()
        raw = self.take(size)
        if not raw.isascii() or not NAME.fullmatch(raw.decode("ascii")):
            raise ValueError("invalid table name")
        return raw.decode("ascii")

    def cell(self, key):
        tag = self.byte()
        if tag == INTEGER:
            raw = self.varint()
            return (raw >> 1) ^ -(raw & 1)
        if tag in (TEXT, BYTES):
            data = self.take(self.varint())
            if tag == BYTES:
                return bytes(data)
            if b"\0" in data:
                raise ValueError("text cell contains NUL")
            return data.decode("utf-8")
        if key:
            raise ValueError("key cells are integers, text or bytes")
        if tag == NULL:
            return None
        if tag == REAL:
            return unpack("<d", self.take(8))[0]
        raise ValueError(f"unknown cell tag {tag}")


def _transaction(payload):
    reader = _Payload(payload)
    count = reader.varint()
    if not 1 <= count <= MAX_CHANGES:
        raise ValueError("a transaction holds 1 through 65536 changes")
    changes = []
    for _ in range(count):
        kind = reader.byte()
        if kind not in (PUT, DELETE):
            raise ValueError(f"unknown change kind {kind}")
        table = reader.name()
        key = reader.byte()
        if not 1 <= key <= MAX_COLUMNS:
            raise ValueError("key cell count out of range")
        if kind == PUT:
            width = reader.varint()
            if not key <= width <= MAX_COLUMNS:
                raise ValueError("row width out of range")
            row = tuple(reader.cell(i < key) for i in range(width))
            changes.append(Put(table, key, row))
        else:
            changes.append(Delete(table, tuple(reader.cell(True) for _ in range(key))))
    if reader.pos != len(payload):
        raise ValueError("trailing bytes in a transaction")
    return tuple(changes)


def _frame(data, at):
    """Return the payload of a valid record at offset at, or None."""
    if len(data) - at < HEADER:
        return None
    size, check, guard = unpack("<III", data[at:at + HEADER])
    if guard != crc32(data[at:at + 8]) or not 1 <= size <= MAX_PAYLOAD:
        return None
    payload = data[at + HEADER:at + HEADER + size]
    if len(payload) != size or crc32(payload) != check:
        return None
    try:
        _transaction(payload)
    except (ValueError, UnicodeDecodeError):
        return None
    return payload


def read(data: bytes) -> Log:
    """Return the committed transactions and the end of the last one.

    Reading stops at the first byte that does not start a valid record.
    The log is torn when no valid record starts at or after that byte: an
    interrupted final append, safe to cut at `valid`. Otherwise committed
    data follows the damage and the log is refused.
    """
    if len(data) < len(MAGIC):
        if MAGIC.startswith(data):
            return Log((), 0, bool(data))
        raise ValueError("not a KTL1 log")
    if data[:4] != MAGIC:
        raise ValueError("not a KTL1 log")
    at = len(MAGIC)
    transactions = []
    while at < len(data):
        payload = _frame(data, at)
        if payload is None:
            break
        transactions.append(_transaction(payload))
        at += HEADER + len(payload)
    if at < len(data):
        for later in range(at + 1, len(data) - HEADER + 1):
            if _frame(data, later) is not None:
                raise ValueError(f"damaged record at byte {at} before committed data")
    return Log(tuple(transactions), at, at < len(data))


def _order(value):
    if type(value) is int:
        return (0, value)
    if type(value) is str:
        return (1, value.encode("utf-8"))
    return (2, value)


def _key(row, count):
    return tuple(_order(v) for v in row[:count])


def apply(tables: dict[str, Table], transactions, keys: dict[str, int]) -> dict[str, Table]:
    """Replay transactions over tables kept in key order.

    keys names how many leading columns form each table's key. Replaying
    the same transactions twice gives the same tables as replaying them once.
    """
    rows = {name: list(table.rows) for name, table in tables.items()}
    for name, count in keys.items():
        current = [_key(row, count) for row in rows.get(name, ())]
        if any(a >= b for a, b in zip(current, current[1:])):
            raise ValueError(f"table {name} is not in strictly increasing key order")
    for transaction in transactions:
        for change in transaction:
            if change.table not in rows or change.table not in keys:
                raise ValueError(f"unknown keyed table {change.table}")
            count = keys[change.table]
            table_rows = rows[change.table]
            if type(change) is Put:
                if change.key != count or len(change.row) != len(tables[change.table].columns):
                    raise ValueError(f"put does not match table {change.table}")
                target = _key(change.row, count)
            else:
                if len(change.key) != count:
                    raise ValueError(f"delete does not match table {change.table}")
                target = _key(change.key, count)
            low, high = 0, len(table_rows)
            while low < high:
                middle = (low + high) // 2
                if _key(table_rows[middle], count) < target:
                    low = middle + 1
                else:
                    high = middle
            found = low < len(table_rows) and _key(table_rows[low], count) == target
            if type(change) is Put:
                if found:
                    table_rows[low] = change.row
                else:
                    table_rows.insert(low, change.row)
            elif found:
                del table_rows[low]
    return {name: Table(tables[name].columns, tuple(rows[name])) for name in tables}
