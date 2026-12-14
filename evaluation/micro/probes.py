"""Differential regression inputs outside the evaluation catalog."""
from random import Random
from struct import pack

from .generate import vector


def extra():
    rng = Random(48310)
    lines = []
    for length in range(1, 20):
        for _ in range(16):
            number = str(rng.randrange(10 ** min(length, 18))).zfill(length).encode()
            lines.extend((number, b"-"+number))
    for offset in range(8):
        yield vector("widths", "integer_parse", b"!"*offset+b"\n".join(lines)+b"\n", offset=offset)
        for ch in (0, 10, 45, 47, 48, 49, 57, 58, 127, 128, 185, 186, 208, 255):
            line = bytearray(b"9876543210123456\n")
            line[offset] = ch
            yield vector("lane", "integer_parse", bytes(line)+b"2\n")
    for token in (b"9223372036854775807", b"9223372036854775808", b"-9223372036854775808",
                  b"-9223372036854775809", b"9999999999999999999x", b"99999999999999999999"):
        for tail in (b"\n", b"\n-\n", b"\n123", b"\n9223372036854775808\n"):
            yield vector("precedence", "integer_parse", b"42\n"+token+tail)
    for length in range(1, 34):
        pos = length % 8
        data = rng.randbytes(pos+length)
        for first in {0, length//2, length-1, length}:
            other = data[:pos+first]+bytes(x ^ 255 for x in data[pos+first:])
            yield vector("prefix", "byte_compare", data, other, offset=pos)
        words = rng.randbytes(8*length)
        for op in ("checked_add_loop", "modular_add_loop"):
            yield vector("tail", op, data[:pos]+words, offset=pos)
    for mask in range(16):
        # Vary every subset of key bytes. Preserve tags and the order of equal keys.
        lanes = sum(0xff << (8*i) for i in range(4) if (mask >> i) & 1)
        keys = [rng.getrandbits(32) & lanes for _ in range(257)]
        rows = b"".join(pack("<II", key, i) for i,key in enumerate(keys+keys[::-1]))
        yield vector("passes", "stable_sort", b"abc"+rows, offset=3)
    for n in (1, 2, 31, 255, 256, 257, 1024):
        keys = [0, 2**32-1]+[(i << 12) | 4095 for i in range(n//2)]
        rows = b"".join(pack("<IIII", keys[i%len(keys)], rng.getrandbits(32), rng.choice(keys), i)
                        for i in range(n))
        yield vector("buckets", "hash_map_lookup", b"abc"+rows, offset=3)
