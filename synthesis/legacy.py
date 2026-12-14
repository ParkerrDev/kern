"""Translate explicitly named five-field register profiles to a normalized replay batch."""

from dataclasses import dataclass
import math
import struct


@dataclass(frozen=True)
class Profile:
    registers: int
    length: int
    double: bool
    cycle: bool
    clip: float
    epsilon: float
    constants: tuple
    ops: tuple
    wrap: bool = False
    inputs: int = 0


# Profile-specific tables are part of the encoding. Only the first six opcodes
# (input, constant, add, subtract, multiply and divide) are shared by all four.
BASE = tuple(range(6))
PROFILES = {
    "trading": Profile(8, 64, False, False, 1e9, 1e-9,
                       (0, 1, -1, .5, -.5, 2, -2, 3, .25, 1.5, 5, 10, .1, -.1, 0, 1),
                       BASE + (6, 7, 8, 9, 10, 12, 13, 14)),
    "classify": Profile(8, 64, False, False, 1e12, 1e-9,
                        (0, 1, 2, 3, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, .5),
                        BASE + (6, 7, 8, 9, 11, 12), inputs=18),
    "physics": Profile(8, 48, True, True, 1e30, 1e-12,
                       (math.pi, 299792458, 6.674e-11, 2.195e-18, math.log(10), 1/math.log(10),
                        0, 1, 2, 3, 4, 5,
                        .5, .25, .1, .75, 1.5, -1, -.5, -2) + tuple(10.**i for i in range(-13, 14)),
                       BASE + (15, 18, 19, 9, 8, 17, 6, 7, 20, 13)),
    "policy": Profile(12, 48, True, False, 1e6, 1e-9,
                      (0, 1, -1, .5, -.5, 2, -2, .25, 4, .1, -.1, 8, 16, .75, 3, 32),
                      BASE + (6, 7, 8, 9, 11, 12, 13, 14, 15, 16), wrap=True),
}


def bits(value):
    return struct.unpack("<Q", struct.pack("<d", value))[0]


def real(word):
    return struct.unpack("<d", struct.pack("<Q", word))[0]


def packet(profile, programs, rows):
    if profile not in PROFILES:
        raise ValueError("unknown replay profile")
    p = PROFILES[profile]
    if not isinstance(programs, list) or not 1 <= len(programs) <= 64:
        raise ValueError("expected 1 to 64 programs")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4096:
        raise ValueError("expected 1 to 4096 rows")
    cols = len(rows[0])
    if not 1 <= cols <= 256 or (p.inputs and cols != p.inputs):
        raise ValueError("invalid replay row width")
    n = p.registers
    words = [cols, n, p.double, p.cycle, bits(p.clip), bits(p.epsilon), len(programs), len(rows)]
    for program in programs:
        if not isinstance(program, list) or len(program) > p.length:
            raise ValueError("invalid replay program length")
        words.append(len(program))
        for gene in program:
            if not isinstance(gene, list) or len(gene) != 5 or any(
                    type(v) is not int or not -2**31 <= v < 2**31 for v in gene):
                raise ValueError("expected five signed 32-bit fields")
            op, dst, a, b, c = gene
            if p.wrap:
                op %= len(p.ops)
            code = p.ops[op] if 0 <= op < len(p.ops) else 21
            imm = bits(p.constants[c % len(p.constants)]) if code == 1 else c % cols
            words.extend((code, dst % n, a % n, b % n, imm))
    for row in rows:
        if not isinstance(row, list) or len(row) != cols or any(
                type(v) not in (int, float) or not math.isfinite(v) for v in row):
            raise ValueError("expected rectangular finite inputs")
        words.extend(bits(v) for v in row)
    return struct.pack(f"<{len(words)}Q", *words)
