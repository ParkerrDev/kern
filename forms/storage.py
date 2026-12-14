"""KTB1 column storage for validated Kern tables."""
from binascii import crc32
from struct import iter_unpack

from .table import MAX_BYTES, MAX_CELLS, MAX_COLUMNS, MAX_ROWS, NAME, Table

MAGIC = b"KTB1"
PLAIN, TEXT, FIXED, DELTA, RUNS = range(1, 6)
NULLABLE = 0x80
MIN_I64, MAX_I64 = -(1 << 63), (1 << 63) - 1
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
            raw = value.encode("utf-8")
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
        else:
            output[position] |= TEXT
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
        value = 0
        for shift in range(0, 64, 7):
            byte = self.byte()
            if shift == 63 and byte > 1:
                raise ValueError("integer exceeds 64 bits")
            value |= (byte & 127) << shift
            if byte < 128:
                if shift and byte == 0:
                    raise ValueError("nonminimal integer")
                return value
        raise ValueError("unterminated integer")

    def text(self, token, entries, literals):
        index = token >> 1
        if token & 1:
            if index >= len(entries):
                raise ValueError("missing text reference")
            value, size = entries[index]
        else:
            size = index
            if size > self.text_left:
                raise ValueError("expanded text exceeds table limit")
            value = self.take(size).tobytes().decode("utf-8")
            if value in literals or "\0" in value:
                raise ValueError("duplicate literal or NUL in text")
            literals.add(value)
            entries.append((value, size))
        # Charge references before materializing the table or escaping values.
        self.text_left -= size
        if self.text_left < 0:
            raise ValueError("expanded text exceeds table limit")
        return value

    def signed(self):
        token = self.unsigned()
        return (token >> 1) ^ -(token & 1)

    def integers(self, mode, count):
        if mode == PLAIN:
            return [self.signed() for _ in range(count)]
        if mode == FIXED:
            return [x for x, in iter_unpack("<q", self.take(8 * count))]
        if count < 2:
            raise ValueError("delta columns need at least two values")
        values = [self.signed()]
        previous = None
        while len(values) < count:
            length = self.unsigned() if mode == RUNS else 1
            if not 1 <= length <= count - len(values):
                raise ValueError("invalid delta run length")
            step = self.signed()
            if mode == RUNS and previous == step:
                raise ValueError("split delta run")
            base = values[-1]
            if not MIN_I64 <= base + length * step <= MAX_I64:
                raise ValueError("delta exceeds i64")
            if length == 1:
                values.append(base + step)
            else:
                values.extend(base + i * step for i in range(1, length + 1))
            previous = step
        return values

    def column(self, rows):
        tag = self.byte()
        if tag == 0:
            return [None] * rows
        mode = tag & ~NULLABLE
        if mode not in (PLAIN, TEXT, FIXED, DELTA, RUNS) or not rows:
            raise ValueError("invalid column tag")
        present = None
        count = rows
        if tag & NULLABLE:
            present = self.take((rows + 7) // 8)
            if rows % 8 and present[-1] >> (rows % 8):
                raise ValueError("nonzero bitmap padding")
            count = sum(x.bit_count() for x in present)
            if count in (0, rows):
                raise ValueError("redundant presence bitmap")
        if mode == TEXT:
            entries, literals = [], set()
            values = [self.text(self.unsigned(), entries, literals) for _ in range(count)]
        else:
            values = self.integers(mode, count)
        if present is None:
            return values
        cells = iter(values)
        return [next(cells) if present[i // 8] & (1 << (i % 8)) else None for i in range(rows)]


def decode(data: bytes) -> Table:
    if type(data) is not bytes or not 13 <= len(data) <= MAX_FILE:
        raise ValueError("invalid KTB1 file size or type")
    body = memoryview(data)[:-4]
    if crc32(body) != int.from_bytes(data[-4:], "little"):
        raise ValueError("table checksum mismatch")
    reader = _Reader(body)
    if reader.take(4) != MAGIC:
        raise ValueError("unsupported table version")
    width, height = reader.byte(), reader.unsigned()
    if not (1 <= width <= MAX_COLUMNS and height <= MAX_ROWS and width * height <= MAX_CELLS):
        raise ValueError("invalid table dimensions")
    columns, values = [], []
    for _ in range(width):
        name = reader.take(reader.byte()).tobytes().decode("ascii")
        if not NAME.fullmatch(name) or name in columns:
            raise ValueError("invalid or duplicate column name")
        columns.append(name)
        values.append(reader.column(height))
    if reader.pos != len(body):
        raise ValueError("trailing table data")
    return Table(tuple(columns), tuple(zip(*values, strict=True)))
