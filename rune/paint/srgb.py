"""Build the sRGB lists offline with the Python standard library.

Run python3 -B rune/paint/srgb.py to regenerate or add --check to compare.
The transfer equations follow rune-ref 6310d14246e7, src/lib.rs. Using a
host power function changes some channels by a binary32 unit. The reduced
power implementation below follows libm 0.2.16 src/math/powf.rs only for
the two sRGB exponents and their positive, normal input and output ranges.
"""

# Adapted from FreeBSD /usr/src/lib/msun/src/e_powf.c via rust-lang/libm.
# Conversion to float by Ian Lance Taylor, Cygnus Support, ian@cygnus.com.
# Copyright (C) 1993 by Sun Microsystems, Inc. All rights reserved.
#
# Developed at SunPro, a Sun Microsystems, Inc. business.
# Permission to use, copy, modify, and distribute this
# software is freely granted, provided that this notice
# is preserved.

import argparse
import struct
from bisect import bisect_right
from pathlib import Path

FLOAT = struct.Struct("<f")
WORD = struct.Struct("<I")
TABLE = Path(__file__).with_name("srgb.kn")


def f(x):
    """Round one operation to binary32."""
    return FLOAT.unpack(FLOAT.pack(x))[0]


def bits(x):
    return WORD.unpack(FLOAT.pack(x))[0]


def value(word):
    return FLOAT.unpack(WORD.pack(word))[0]


def high(x):
    return value(bits(x) & 0xFFFFF000)


def polynomial(x, coefficients):
    result = coefficients[-1]
    for coefficient in reversed(coefficients[:-1]):
        result = f(coefficient + f(result * x))
    return result


LOG = tuple(
    map(
        f,
        (
            0.60000002384,
            0.42857143283,
            0.33333334327,
            0.27272811532,
            0.23066075146,
            0.20697501302,
        ),
    )
)
EXP = tuple(
    map(
        f,
        (
            0.16666667163,
            -2.7777778450e-3,
            6.6137559770e-5,
            -1.6533901999e-6,
            4.1381369442e-8,
        ),
    )
)


def split_log2(x):
    # Reduce to a neighborhood of 1 or 1.5 and retain the low bits lost
    # in the quotient (x - base) / (x + base).
    exponent, fraction = divmod(bits(x), 1 << 23)
    n = exponent - 127
    word = fraction | 0x3F800000
    shifted = 0x1CC471 < fraction < 0x5DB3D7
    if fraction >= 0x5DB3D7:
        word -= 1 << 23
        n += 1
    a = value(word)
    base = 1.5 if shifted else 1.0
    delta = f(a - base)
    inverse = f(1 / f(a + base))
    s = f(delta * inverse)
    sh = high(s)
    th = value((((word >> 1) & 0xFFFFF000) | 0x20000000) + 0x400000 + (shifted << 21))
    tl = f(a - f(th - base))
    sl = f(inverse * f(f(delta - f(sh * th)) - f(sh * tl)))

    square = f(s * s)
    r = f(f(square * square) * polynomial(square, LOG))
    r = f(r + f(sl * f(sh + s)))
    square = f(sh * sh)
    th = high(f(3 + square) + r)
    tl = f(r - f(f(th - 3) - square))
    u = f(sh * th)
    v = f(f(sl * th) + f(tl * s))
    ph = high(u + v)
    pl = f(v - f(ph - u))
    zh = f(value(0x3F764000) * ph)
    zl = f(f(value(0xB8F623C6) * ph) + f(pl * value(0x3F76384F)))
    offset = value(0x3F15C000) if shifted else 0
    if shifted:
        zl = f(zl + value(0x35D1CFDC))
    head = high(f(f(zh + zl) + offset) + n)
    return head, f(zl - f(f(f(head - n) - offset) - zh))


def power(x, y):
    if x == 1:
        return 1.0
    head, tail = split_log2(x)
    hi = high(y)
    pl = f(f(f(y - hi) * head) + f(y * tail))
    ph = f(hi * head)

    # Reconstruct 2**(y * log2(x)) with the power of two factored out.
    z = f(pl + ph)
    n = -int(-z + 0.5) if z < -0.5 else 0
    ph = f(ph - n)
    t = value(bits(pl + ph) & 0xFFFF8000)
    u = f(t * value(0x3F317200))
    v = f(f(f(pl - f(t - ph)) * value(0x3F317218)) + f(t * value(0x35BFBE8C)))
    z = f(u + v)
    w = f(v - f(z - u))
    t = f(z * z)
    p = f(z - f(t * polynomial(t, EXP)))
    r = f(f(f(z * p) / f(p - 2)) - f(w + f(z * w)))
    return value(bits(1 - f(r - z)) + (n << 23))


def decode(channel):
    v = f(channel / 255)
    if v <= f(0.04045):
        return f(v / f(12.92))
    return power(f(f(v + f(0.055)) / f(1.055)), f(2.4))


def encode(v):
    if v <= f(0.0031308):
        y = f(v * f(12.92))
    else:
        y = f(f(f(1.055) * power(v, f(1 / f(2.4)))) - f(0.055))
    return int(f(255 * y) + 0.5)


def threshold(channel):
    # Search the actual quantizer. A rounded inverse of a half-byte
    # boundary can differ by multiple words from the first matching input.
    lo, hi = 0, bits(1)
    while lo < hi:
        mid = (lo + hi) // 2
        if encode(value(mid)) < channel:
            lo = mid + 1
        else:
            hi = mid
    if encode(value(lo - 1)) != channel - 1 or encode(value(lo)) != channel:
        raise ValueError(f"invalid channel boundary {channel}")
    return lo


def declaration(name, words):
    lines = [
        "  " + " ".join(map(str, words[i : i + 6])) for i in range(0, len(words), 6)
    ]
    return "\n".join([f"list {name} {{", *lines, "}"])


def generate():
    linear = [bits(decode(i)) for i in range(256)]
    steps = [threshold(i) for i in range(1, 256)]
    if any(bisect_right(steps, x) != i for i, x in enumerate(linear)):
        raise ValueError("sRGB bytes did not round trip")
    return "\n".join(
        [
            "# Regenerate with python3 -B rune/paint/srgb.py",
            declaration("srgb_linear", linear),
            declaration("srgb_steps", steps),
            "",
        ]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    result = generate()
    if parser.parse_args().check:
        if result != TABLE.read_text():
            raise SystemExit("sRGB tables have changed")
    else:
        TABLE.write_text(result)
