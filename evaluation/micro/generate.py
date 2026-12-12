"""Content-addressed public inputs. The same requests apply to both CPU targets."""

from dataclasses import dataclass
from hashlib import shake_256
from struct import iter_unpack, pack

from .oracle import HEADER, MAGIC

OPS = ("byte_scan", "byte_copy", "byte_compare", "integer_parse", "checked_add_loop",
       "modular_add_loop", "stable_sort", "hash_map_lookup")
NEEDLE = 0xA5
MASK = (1 << 64) - 1
FLIP = bytes(x ^ 255 for x in range(256))


@dataclass(frozen=True)
class Vector:
    label: str
    operation: str
    packet: bytes


def vector(label, op, left, right=b"", *, n=None, needle=NEEDLE, offset=0):
    if n is None:
        n = len(left) - offset
    header = HEADER.pack(MAGIC, offset, n, len(left), len(right), needle)
    return Vector(label, op, header + left + right)


def stream(seed, domain, size):
    key = f"KERNMIC1/{seed}/{domain}/{size}".encode("ascii")
    return shake_256(key).digest(size)


def words(data):
    return (x for (x,) in iter_unpack("<Q", data))


def map_records(raw, condition):
    rows = list(iter_unpack("<IIII", raw))
    count = len(rows)
    # Distinct even keys with randomized low bits. Odd queries miss.
    keys = [(i * 0x9E3779B2 + 2 * rows[0][0]) % (1 << 32) for i in range(count)]
    if condition == "all_equal":
        keys = [0] * count
    elif condition == "reverse_order":
        keys = list(range(2 * count, 0, -2))
    elif condition == "adversarial_hash_collision":
        keys = [i << 9 for i in range(count)]
    for i, (_, value, a, b) in enumerate(rows):
        hit = keys[a % count]
        miss = (b | 1) if condition != "adversarial_hash_collision" else hit + (1 << 30)
        yield pack("<IIII", keys[i], value, hit, miss)


def payload(op, seed, size, condition=""):
    raw = stream(seed, op, size)
    if op.startswith("byte_"):
        if condition == "all_equal":
            return bytes([NEEDLE]) * size
        if condition == "reverse_order":
            return bytes(range(size, 0, -1))
        if op == "byte_scan" and size:
            return raw[:-1].replace(bytes([NEEDLE]), b"\x00") + bytes([NEEDLE])
        return raw
    if op == "hash_map_lookup":
        return b"".join(map_records(raw, condition))
    width = 16 if op == "integer_parse" else 8
    numbers = list(words(raw[:8 * (size // width)]))
    if condition == "all_equal":
        numbers = [7] * len(numbers)
    elif condition == "reverse_order":
        numbers = list(range(len(numbers), 0, -1))
    if op == "stable_sort":
        # Duplicate keys, with distinct nonmonotone tags to expose tie reordering.
        span = max(1, min(251, len(numbers) // 2))
        return b"".join(pack("<II", x if condition in {"all_equal", "reverse_order"} else x % span,
                             (0x9E3779B1 * (i + 1)) & 0xFFFFFFFF)
                        for i, x in enumerate(numbers))
    if op == "modular_add_loop":
        return b"".join(pack("<Q", x) for x in numbers)
    if condition not in {"all_equal", "reverse_order"}:
        numbers = [x % 2_000_001 - 1_000_000 for x in numbers]
    if op == "integer_parse":
        return "".join(f"{x:015d}\n" for x in numbers).encode("ascii")
    if op == "checked_add_loop":
        return b"".join(pack("<q", x) for x in numbers)
    raise ValueError(op)


def primary(op, seed, size, label="base", condition=""):
    left = payload(op, seed, size, condition)
    if len(left) != size:
        raise ValueError("fixture shape differs from catalog")
    right = b""
    if op == "byte_copy":
        right = left.translate(FLIP)
    elif op == "byte_compare":
        right = left
        if left and condition != "all_equal":
            right = left[:-1] + bytes([left[-1] ^ 128])
    unaligned = condition == "unaligned"
    if unaligned:
        left = b"\xd3" + left
        if right:
            right = b"\x3d" + right
    return vector(label, op, left, right, offset=int(unaligned))


def transform(base):
    op = base.operation
    _, _, n, _, _, needle = HEADER.unpack_from(base.packet)
    left, right = base.packet[HEADER.size:HEADER.size + n], base.packet[HEADER.size + n:]
    if op == "byte_scan":
        left, needle = left.translate(FLIP), needle ^ 255
    elif op == "byte_copy":
        left, right = left.translate(FLIP), right.translate(FLIP)
    elif op == "byte_compare":
        left, right = right, left
    elif op in {"integer_parse", "checked_add_loop", "modular_add_loop"}:
        width = 16 if op == "integer_parse" else 8
        left = b"".join(left[i:i + width] for i in range(n - width, -1, -width))
    elif op == "stable_sort":
        left = b"".join(pack("<II", key, tag ^ 0xFFFFFFFF)
                        for key, tag in iter_unpack("<II", left))
    elif op == "hash_map_lookup":
        left = b"".join(pack("<IIII", key, value, b, a)
                        for key, value, a, b in iter_unpack("<IIII", left))
    else:
        raise ValueError(op)
    return vector("transform", op, left, right, needle=needle)


def boundary(condition, seed):
    if condition == "adversarial_hash_collision":
        yield primary("hash_map_lookup", seed, 4096, "collision", condition)
        return
    if condition not in {"unaligned", "empty", "one_element", "all_equal", "reverse_order"}:
        raise ValueError(condition)
    for op in OPS:
        element = (1 if op.startswith("byte_") else
                   16 if op in {"integer_parse", "hash_map_lookup"} else 8)
        size = {"empty": 0, "one_element": element}.get(condition, 64)
        yield primary(op, seed, size, op, condition)
    if condition == "empty":
        yield vector("short-source", "byte_scan", b"", n=1)
        yield vector("short-destination", "byte_copy", b"x", n=1)
    if condition == "one_element":
        for label, item in [("invalid", b"1x\n"), ("unterminated", b"1"),
                            ("empty-field", b"\n"), ("embedded-zero", b"1\x00\n"),
                            ("positive-overflow", b"9223372036854775808\n"),
                            ("negative-overflow", b"-9223372036854775809\n"),
                            ("min", b"-9223372036854775808\n"), ("max", b"9223372036854775807\n")]:
            yield vector(label, "integer_parse", item)
        for label, value, step in [("overflow", (1 << 63) - 1, 1), ("underflow", -(1 << 63), -1)]:
            yield vector(label, "checked_add_loop", pack("<qqq", value, step, -step))
        yield vector("truncated-word", "checked_add_loop", b"\x01" * 7)
        yield vector("truncated-record", "hash_map_lookup", b"\x00" * 8)


def primitive(op):
    if op == "modular_u64_add":
        edges = (0, 1, 1 << 63, (1 << 63) - 1, MASK)
        for i, a in enumerate(edges):
            for j, b in enumerate(edges):
                yield vector(f"sum-{i}-{j}", op, pack("<QQ", a, b))
        yield vector("missing-operand", op, pack("<Q", 3))
        return
    if op not in {"bounded_byte_scan", "bounded_byte_copy"}:
        raise ValueError(op)
    for n in (0, 1, 15, 16, 17, 63, 64, 65, 4096):
        body = stream(1703, op, n).replace(b"\xa5", b"\x00")
        if op == "bounded_byte_scan":
            yield vector(f"absent-{n}", op, body + b"\xa5", n=n)
            if n:
                yield vector(f"last-{n}", op, body[:-1] + b"\xa5")
                yield vector(f"first-{n}", op, b"\x11" + b"\xa5" * n, offset=1)
        else:
            yield vector(f"exact-{n}", op, body, body.translate(FLIP))
            yield vector(f"guarded-{n}", op, b"\x10" + body + b"\x20",
                         b"\x01" + body.translate(FLIP) + b"\x02", offset=1, n=n)
    yield vector("short-source", op, b"abc", b"0000", n=4)
    yield vector("wrapped-bound", op, b"1234", b"5678", n=MASK, offset=1)
    if op == "bounded_byte_copy":
        yield vector("short-destination", op, b"abcd", b"000", n=4)
    else:
        yield vector("zero-byte", op, b"aaa\x00\xff", needle=0)
        yield vector("high-byte", op, b"\x80\xff\x00", needle=255)


def expand(case):
    params = case["parameters"]
    if case["suite_id"] == "BS-ASM":
        yield from primitive(params["operation"])
    elif case["core_performance_case"]:
        base = primary(params["operation"], params["seed"], params["size_bytes"])
        yield base
        yield transform(base)
    else:
        yield from boundary(params["condition"], params["seed"])
