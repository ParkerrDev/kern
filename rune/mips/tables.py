"""Regenerate the linear-light mip tables with python3 -B -m rune.mips.tables."""

import argparse
import sys
from bisect import bisect_right
from decimal import Context, Decimal, localcontext
from pathlib import Path

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rune.paint.srgb import bits, declaration, f, power, value

TABLE = Path(__file__).with_name("tables.kn")


def rounded_power(base, exponent):
    # Rune motion uses f32::powf. Paint's reduced libm result can differ by
    # one word. Resolve its nearest neighbors offline without a host powf.
    center = bits(power(base, exponent))
    target = Decimal(base) ** Decimal(exponent)
    lo, mid, hi = (value(center + step) for step in (-1, 0, 1))
    if not Decimal(lo) <= target <= Decimal(hi):
        raise ValueError("power approximation fell outside the rounding window")
    return min((lo, mid, hi), key=lambda x: (abs(Decimal(x) - target), bits(x) & 1))


def linear(channel):
    v = f(channel / 255)
    if v <= f(0.04045):
        return f(v / f(12.92))
    return rounded_power(f(f(v + f(0.055)) / f(1.055)), f(2.4))


def encoded(code):
    v = f(code / 65535)
    if v <= f(0.0031308):
        y = f(v * f(12.92))
    else:
        y = f(f(f(1.055) * rounded_power(v, f(1 / f(2.4)))) - f(0.055))
    return int(f(255 * y) + 0.5)


def integer_boundary(k, edge):
    # rune-image/src/mips/srgb.rs starts at the inverse half-byte boundary
    # and advances until the forward conversion crosses into byte k + 1.
    start = int(f(edge * 65535))
    for code in range(start, 65536):
        if encoded(code) > k:
            return code
    raise ValueError(f"no integer threshold after {k}")


def generate():
    with localcontext(Context(prec=60)):
        decode = [linear(i) for i in range(256)]
        up = [linear(i + 0.5) for i in range(255)]
        decode16 = [int(f(v * 65535) + 0.5) for v in decode]
        up16 = [integer_boundary(i, v) for i, v in enumerate(up)]
    # The task caches the rank of the first code in each bin. One more
    # comparison must suffice for every other code, including the last bin.
    for low in range(0, 65536, 16):
        start = min(254, bisect_right(up16, low))
        if bisect_right(up16, low + 15) > start + 1:
            raise ValueError(f"multiple mip thresholds in bin {low // 16}")
    return "\n".join(
        [
            "# Regenerate with python3 -B -m rune.mips.tables",
            declaration("mip_linear", list(map(bits, decode))),
            declaration("mip_up", list(map(bits, up))),
            declaration("mip_linear16", decode16),
            declaration("mip_up16", up16),
            "",
        ]
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    text = generate()
    if cli.parse_args().check:
        if TABLE.read_text() != text:
            raise SystemExit("mip sRGB tables have changed")
    else:
        TABLE.write_text(text)
