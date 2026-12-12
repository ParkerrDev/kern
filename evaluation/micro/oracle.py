"""Portable reference operations on public fixture bytes, independent of Kern."""

import re
from struct import Struct, iter_unpack, pack

HEADER = Struct("<8sQQQQQ")
MAGIC = b"KERNMIC1"
MOD = 1 << 64
MIN = -(1 << 63)
MAX = (1 << 63) - 1

OK = b"\0"
BOUNDS = b"\1"
SYNTAX = b"\2"
OVERFLOW = b"\3"
SHAPE = b"\4"


def decimal_lines(source):
    values = bytearray()
    if not source:
        return OK
    if not source.endswith(b"\n"):
        return SYNTAX
    for token in source[:-1].split(b"\n"):
        if not re.fullmatch(rb"-?[0-9]{1,19}", token):
            return SYNTAX
        number = int(token)
        if not MIN <= number <= MAX:
            return OVERFLOW
        values.extend(pack("<q", number))
    return OK + values


def checked_sum(source):
    total = 0
    for (number,) in iter_unpack("<q", source):
        total += number
        if not MIN <= total <= MAX:
            return OVERFLOW
    return OK + pack("<q", total)


def lookup(source):
    # Last record wins. All insertions precede every lookup.
    table = {k: value for k, value, _, _ in iter_unpack("<IIII", source)}
    output = bytearray()
    for _, _, a, b in iter_unpack("<IIII", source):
        for query in (a, b):
            output.extend(pack("<BI", query in table, table.get(query, 0)))
    return OK + output


def answer(operation, packet):
    if len(packet) < HEADER.size:
        return SHAPE
    magic, offset, n, left_len, right_len, needle = HEADER.unpack_from(packet)
    if magic != MAGIC or HEADER.size + left_len + right_len != len(packet) or needle > 255:
        return SHAPE
    left = packet[HEADER.size:HEADER.size + left_len]
    right = packet[HEADER.size + left_len:]
    if offset + n > left_len:
        return BOUNDS
    if operation in {"byte_copy", "bounded_byte_copy", "byte_compare"} and offset + n > right_len:
        return BOUNDS
    data = left[offset:offset + n]
    if operation in {"byte_scan", "bounded_byte_scan"}:
        hit = data.find(bytes([needle]))
        return OK + pack("<Q", n if hit < 0 else hit)
    if operation in {"byte_copy", "bounded_byte_copy"}:
        return OK + left + right[:offset] + data + right[offset + n:]
    if operation == "byte_compare":
        other = right[offset:offset + n]
        return OK + pack("<q", (data > other) - (data < other))
    if operation == "integer_parse":
        return decimal_lines(data)
    if n % 8:
        return SHAPE
    if operation == "checked_add_loop":
        return checked_sum(data)
    if operation in {"modular_add_loop", "modular_u64_add"}:
        if operation == "modular_u64_add" and n != 16:
            return SHAPE
        total = sum(x for (x,) in iter_unpack("<Q", data))
        return OK + pack("<Q", total % MOD)
    if operation == "stable_sort":
        ordered = sorted(iter_unpack("<II", data), key=lambda row: row[0])
        return OK + b"".join(pack("<II", *item) for item in ordered)
    if operation == "hash_map_lookup":
        return SHAPE if n % 16 else lookup(data)
    raise ValueError(f"unknown operation {operation}")
