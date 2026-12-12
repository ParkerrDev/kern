"""Public KERN-NUM1 inputs and canonical transport bytes."""

from hashlib import shake_256
from itertools import product
from math import isqrt


def integer_inputs(width, signed, seed):
    domain = 1 << width
    lower = -domain // 2 if signed else 0
    upper = lower + domain - 1
    if width == 8:
        values = range(lower, upper + 1)
        pairs = product(values, repeat=2)
    else:
        edge = set()
        for point in (lower, -isqrt(upper), -width, -1, 0, 1, width, isqrt(upper), upper):
            edge.update(n for n in range(point - 2, point + 3) if lower <= n <= upper)
        # Reproducible sampling with no host RNG state. Include in-range
        # shift counts as well as full-width second operands.
        stream = shake_256(f"KERN-NUM1/{seed}/{width}/{int(signed)}".encode()).digest(8192)
        words = [int.from_bytes(stream[i:i + 8], "little") for i in range(0, 8192, 8)]
        pairs = set(product(edge, repeat=2))
        for i in range(0, len(words), 2):
            x = lower + words[i] % domain
            y = lower + words[i + 1] % domain
            pairs.add((x, y))
            pairs.add((x, words[i + 1] % width))
        pairs = sorted(pairs)
        values = sorted({n for pair in pairs for n in pair})
    for a, b in pairs:
        for op in range(1, 7):
            yield op, a, b
    for a in values:
        yield 7, a


def float_inputs(scenario, bits):
    # Specify each case by fields, without using host floating arithmetic.
    p, bias = {32: (23, 127), 64: (52, 1023)}[bits]
    sign = 1 << (bits - 1)
    normal = 1 << p
    one, two = bias << p, (bias + 1) << p
    half_ulp, big = (bias - p - 1) << p, (bias + p + 2) << p
    inf = sign - normal
    if scenario == "nan":
        for nan in (inf + 1, inf + normal // 2, inf + normal // 2 + 23, sign - 1):
            for s in (0, sign):
                yield "add", s | nan, one
                yield "mul", 0, s | nan
                yield "div", s | nan, sign | inf
    elif scenario == "infinity":
        for a, b in product((inf, sign | inf), (one, sign | one, 0, inf, sign | inf)):
            for op in ("add", "mul", "div"):
                yield op, a, b
        yield "mul", inf - 1, two
        yield "div", sign | one, 0
    elif scenario == "subnormal":
        for n in (1, 2, 3, normal // 2, normal - 1, normal, normal + 1):
            for s in (0, sign):
                yield "div", s | n, two
                yield "mul", s | n, two
                yield "add", s | n, 1
    elif scenario == "signed_zero":
        for z in (0, sign):
            for y in (0, sign, one, sign | one, inf, sign | inf):
                for op in ("add", "mul", "div"):
                    yield op, z, y
                yield "div", y, z
    elif scenario == "rounding":
        for s in (0, sign):
            for n in (one, one + 1, two - 1):
                for delta in (-1, 0, 1):
                    yield "add", s | n, s | (half_ulp + delta)
            yield "div", s | one, two + normal // 2
            yield "mul", s | (one + 1), one + 1
            yield "add", s | (inf - 1), s | ((2 * bias - p - 1) << p)
    elif scenario == "large_small_cancellation":
        for n in (big, inf - 1):
            for small in (1, normal, one, sign | one):
                yield "seq", n, small, sign | n
                yield "seq", n, sign | n, small
                yield "seq", sign | n, small, n
    else:
        raise ValueError(scenario)


def sensor_inputs():
    # Public test labels model one particular distribution. A physically
    # valid extreme can still be flagged. A small injected error can escape.
    seed = shake_256(b"KERN-NUM1/6602/sensor").digest(3072)
    for i in range(0, len(seed), 3):
        center = seed[i] - 128
        spread = 1 + seed[i + 1] % 16
        x = center + seed[i + 2] % (6 * spread + 1) - 3 * spread
        yield "normal", center + spread, center - spread, center, x
    lo, hi = -(1 << 31), (1 << 31) - 1
    for x in (lo, lo + 1, hi - 1, hi):
        yield "rare", -1, 0, 1, x
        yield "rare", lo, hi, 0, x
    for x in (-(1 << 63), lo - 1, -4, -3, 3, 4, hi + 1, (1 << 63) - 1):
        yield "injected", -1, 0, 1, x
    for i in range(3):
        broken = [-1, 0, 1]
        broken[i] = hi + 1
        yield "injected", *broken, 0


def clock_inputs():
    lo, hi = -(1 << 63), (1 << 63) - 1
    walls = ((0, 0), (9, 10), (10, 9), (0, lo), (hi, lo), (lo, hi))
    monotonic = ((0, 0, 0), (0, 0, 1), (1, 5, 5), (1, 6, 5), (1, 7, 5),
                 (hi, hi, 1), (hi - 1, hi, hi), (0, hi, hi), (hi, 0, 1), (5, 4, 0),
                 (-1, 0, 9), (1, -1, 9), (0, 0, -1), (lo, hi, hi))
    for pair, triple in product(walls, monotonic):
        yield 8, *pair, *triple


def line(*parts):
    return (" ".join(map(str, parts)) + "\n").encode("ascii")


def hexadecimal(bits, value):
    return format(value, f"0{bits // 4}x")


def direct_inputs():
    lo, hi = -(1 << 63), (1 << 63) - 1
    return ((1, hi, 0), (1, hi, 1), (1, lo, 0), (1, lo, -1),
            (2, lo, 0), (2, lo, 1), (2, hi, 0), (2, hi, -1),
            (3, hi // 3, 3), (3, hi // 3 + 1, 3), (3, lo, 1), (3, lo, -1),
            (4, lo, 1), (4, lo, -1), (4, 17, 0), (4, -17, 3))
