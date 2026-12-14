"""KTB1 column storage for validated Kern tables."""
from binascii import crc32
from itertools import accumulate, repeat
from struct import pack, unpack
from typing import NamedTuple

from .table import (
    MAX_BYTES,
    MAX_CELLS,
    MAX_COLUMNS,
    MAX_ROWS,
    NAME,
    Table,
    _check_expansion,
    _expansion_fits,
)

MAGIC = b"KTB1"
PLAIN, TEXT, FIXED, DELTA, RUNS, BYTES, REAL = range(1, 8)
NULLABLE = 0x80
MIN_I64, MAX_I64 = -(1 << 63), (1 << 63) - 1
SMALL = tuple((n >> 1) ^ -(n & 1) for n in range(128))
# Header and checksum, column metadata, at most ten varint bytes per
# cell plus its presence bit, and the unescaped bytes of text literals.
MAX_FILE = 12 + 66 * MAX_COLUMNS + 11 * MAX_CELLS + MAX_BYTES


def _put(buffer, number):
    while number >= 128:
        buffer.append(128 | (number & 127))
        number >>= 7
    buffer.append(number)


def _signed(buffer, value):
    _put(buffer, (value << 1) ^ (value >> 63))


def _integers(values):
    plain = bytearray()
    for value in values:
        _signed(plain, value)
    best = (PLAIN, plain)
    if 8 * len(values) < len(plain):
        best = (FIXED, b"".join(v.to_bytes(8, "little", signed=True) for v in values))
    if len(values) == 1:
        return best

    delta = bytearray()
    _signed(delta, values[0])
    runs = delta.copy()
    step, count = None, 0
    previous = values[0]
    for value in values[1:]:
        difference = value - previous
        if not MIN_I64 <= difference <= MAX_I64:
            return best
        _signed(delta, difference)
        if step != difference:
            if count:
                _put(runs, count)
                _signed(runs, step)
            step, count = difference, 0
        previous = value
        count += 1
    _put(runs, count)
    _signed(runs, step)
    return min(best, (DELTA, delta), (RUNS, runs), key=lambda pair: len(pair[1]))


def _text(buffer, values):
    indices = {}
    for value in values:
        if value is None:
            continue
        if value in indices:
            _put(buffer, 2 * indices[value] + 1)
        else:
            indices[value] = len(indices)
            raw = value if type(value) is bytes else value.encode("utf-8")
            _put(buffer, 2 * len(raw))
            buffer.extend(raw)


def encode(table: Table) -> bytes:
    if type(table) is not Table:
        raise ValueError("expected a Kern table")
    output = bytearray(MAGIC)
    output.append(len(table.columns))
    _put(output, len(table.rows))
    for i, (name, kind) in enumerate(zip(table.columns, table.types, strict=True)):
        output.append(len(name))
        output.extend(name.encode("ascii"))
        if kind == "ANY":
            output.append(0)
            continue
        values = [row[i] for row in table.rows]
        position = len(output)
        output.append(0)
        if None in values:
            output[position] = NULLABLE
            present = bytearray((len(values) + 7) // 8)
            for j, value in enumerate(values):
                if value is not None:
                    present[j // 8] |= 1 << (j % 8)
            output.extend(present)
        if kind == "INTEGER":
            tag, payload = _integers([v for v in values if v is not None])
            output[position] |= tag
            output.extend(payload)
        elif kind == "REAL":
            output[position] |= REAL
            output.extend(b"".join(pack("<d", v) for v in values if v is not None))
        else:
            output[position] |= BYTES if kind == "BYTES" else TEXT
            _text(output, values)
    output.extend(crc32(output).to_bytes(4, "little"))
    return bytes(output)


class _Reader:
    def __init__(self, body):
        self.body = body
        self.pos = 0
        self.text_left = MAX_BYTES

    def take(self, count):
        start = self.pos
        if count > len(self.body) - start:
            raise ValueError("truncated column data")
        self.pos += count
        return self.body[start:self.pos]

    def byte(self):
        if self.pos >= len(self.body):
            raise ValueError("truncated column data")
        value = self.body[self.pos]
        self.pos += 1
        return value

    def unsigned(self):
        value = self.byte()
        if value < 128:
            return value
        value &= 127
        for shift in range(7, 64, 7):
            byte = self.byte()
            if shift == 63 and byte > 1:
                raise ValueError("integer exceeds 64 bits")
            value |= (byte & 127) << shift
            if byte < 128:
                if byte == 0:
                    raise ValueError("nonminimal integer")
                return value
        raise ValueError("unterminated integer")

    def text(self, count, keep, raw=False):
        entries, literals, values = [], set(), []
        body, pos, left = self.body, self.pos, self.text_left
        end = len(body)
        for _ in range(count):
            if pos >= end:
                raise ValueError("truncated column data")
            token = body[pos]
            if token < 128:
                pos += 1
            else:
                self.pos = pos
                token = self.unsigned()
                pos = self.pos
            index = token >> 1
            if token & 1:
                if index >= len(entries):
                    raise ValueError("missing text reference")
                value, size = entries[index]
            else:
                size = index
                if size > left:
                    raise ValueError("expanded text exceeds table limit")
                if size > end - pos:
                    raise ValueError("truncated column data")
                value = body[pos:pos + size].tobytes() if raw else str(body[pos:pos + size], "utf-8")
                pos += size
                if value in literals or (not raw and "\0" in value):
                    raise ValueError("duplicate literal or NUL in text")
                literals.add(value)
                entries.append((value, size))
            # Charge references even in columns omitted from a query.
            left -= size
            if left < 0:
                raise ValueError("expanded text exceeds table limit")
            if keep:
                values.append(value)
        self.pos, self.text_left = pos, left
        return values if keep else None

    def signed(self):
        token = self.unsigned()
        return (token >> 1) ^ -(token & 1)

    def sequence(self, count, base, keep):
        # An ASCII byte string has no continuation bits. This is also
        # sufficient to establish minimality and the range of each step.
        small = self.body[self.pos:self.pos + count].tobytes()
        if len(small) == count and small.isascii():
            self.pos += count
            if base is None:
                return list(map(SMALL.__getitem__, small)) if keep else None
            # Every one-byte difference lies in [-64, 63].
            safe = MIN_I64 + 64 * count <= base <= MAX_I64 - 63 * count
            if safe and not keep:
                return None
            values = list(accumulate(map(SMALL.__getitem__, small), initial=base))
            if not safe and (min(values) < MIN_I64 or max(values) > MAX_I64):
                raise ValueError("delta exceeds i64")
            return values if keep else None
        values = [] if base is None else [base]
        for _ in range(count):
            value = self.signed()
            if base is not None:
                base += value
                if not MIN_I64 <= base <= MAX_I64:
                    raise ValueError("delta exceeds i64")
                value = base
            if keep:
                values.append(value)
        return values if keep else None

    def integers(self, mode, count, keep):
        if mode == PLAIN:
            return self.sequence(count, None, keep)
        if mode == FIXED:
            payload = self.take(8 * count)
            return unpack(f"<{count}q", payload) if keep else None
        if count < 2:
            raise ValueError("delta columns need at least two values")
        base = self.signed()
        if mode == DELTA:
            return self.sequence(count - 1, base, keep)
        values = [base]
        previous = None
        remaining = count - 1
        while remaining:
            length = self.unsigned()
            if not 1 <= length <= remaining:
                raise ValueError("invalid delta run length")
            step = self.signed()
            if previous == step:
                raise ValueError("split delta run")
            last = base + length * step
            if not MIN_I64 <= last <= MAX_I64:
                raise ValueError("delta exceeds i64")
            if keep:
                if length == 1:
                    values.append(last)
                elif step == 0:
                    values.extend(repeat(base, length))
                else:
                    values.extend(range(base + step, last + step, step))
            previous, base = step, last
            remaining -= length
        return values if keep else None

    def column(self, rows, keep):
        tag = self.byte()
        if tag == 0:
            return "ANY", (None,) * rows if keep else None
        mode = tag & ~NULLABLE
        if mode not in (PLAIN, TEXT, FIXED, DELTA, RUNS, BYTES, REAL) or not rows:
            raise ValueError("invalid column tag")
        present = None
        count = rows
        if tag & NULLABLE:
            present = self.take((rows + 7) // 8)
            if rows % 8 and present[-1] >> (rows % 8):
                raise ValueError("nonzero bitmap padding")
            count = int.from_bytes(present, "little").bit_count()
            if count in (0, rows):
                raise ValueError("redundant presence bitmap")
        if mode in (TEXT, BYTES):
            kind = "TEXT" if mode == TEXT else "BYTES"
            values = self.text(count, keep, mode == BYTES)
        elif mode == REAL:
            kind = "REAL"
            payload = self.take(8 * count)
            values = unpack(f"<{count}d", payload) if keep else None
        else:
            kind = "INTEGER"
            values = self.integers(mode, count, keep)
        if not keep or present is None:
            return kind, values
        cells = iter(values)
        return kind, [next(cells) if present[i // 8] & (1 << (i % 8)) else None for i in range(rows)]


class _Scan(NamedTuple):
    columns: tuple
    types: tuple
    values: tuple
    height: int

    @property
    def rows(self):
        if not self.columns:
            return repeat((), self.height)
        return zip(*self.values, strict=True)


def _syndrome(data: bytes) -> int:
    if type(data) is not bytes or not 13 <= len(data) <= MAX_FILE:
        raise ValueError("invalid KTB1 file size or type")
    return crc32(memoryview(data)[:-4]) ^ int.from_bytes(data[-4:], "little")


def _scan(data: bytes, needed=None) -> _Scan:
    if _syndrome(data):
        raise ValueError("table checksum mismatch")
    body = memoryview(data)[:-4]
    reader = _Reader(body)
    if reader.take(4) != MAGIC:
        raise ValueError("unsupported table version")
    width, height = reader.byte(), reader.unsigned()
    if not (1 <= width <= MAX_COLUMNS and height <= MAX_ROWS and width * height <= MAX_CELLS):
        raise ValueError("invalid table dimensions")
    names, columns, types, values = set(), [], [], []
    header = width - 1
    for _ in range(width):
        name = reader.take(reader.byte()).tobytes().decode("ascii")
        if not NAME.fullmatch(name) or name in names:
            raise ValueError("invalid or duplicate column name")
        names.add(name)
        header += len(name)
        keep = needed is None or name in needed
        kind, cells = reader.column(height, keep)
        if keep:
            columns.append(name)
            types.append(kind)
            values.append(cells)
    if reader.pos != len(body):
        raise ValueError("trailing table data")
    result = _Scan(tuple(columns), tuple(types), tuple(values), height)
    # Each UTF-8 scalar costs at least one byte. Charge all columns, even
    # when a query needs only a few. Near the limit count exact literals.
    if not _expansion_fits(header, width * height, MAX_BYTES - reader.text_left):
        if len(columns) < width:
            return _scan(data)
        _check_expansion(header, result.columns, result.rows)
    return result


def decode(data: bytes) -> Table:
    scan = _scan(data)
    # The wire reader already validated names, dimensions, homogeneous
    # types, i64 bounds, Unicode, nullability and expanded size. Freeze
    # its rows here. No caller can supply an unchecked table or schema.
    result = object.__new__(Table)
    object.__setattr__(result, "columns", scan.columns)
    object.__setattr__(result, "types", scan.types)
    object.__setattr__(result, "rows", tuple(scan.rows))
    return result
