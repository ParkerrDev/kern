"""Check Rune placement examples and exact rational scaling on both Kern targets."""

import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

FIT, FILL, STRETCH, UNSCALED = range(4)
START, CENTER, END = range(3)
UNIT = 65536


def fixtures():
    # rune-image/src/place_tests.rs. Each row gives one axis. Crop endpoints
    # here are in source texels, converted from Rune's normalized fractions.
    rows = [
        ((FIT, 100, 100, 300, 100, CENTER), (0, 100, 0, 300)),
        ((FIT, 100, 100, 100, 300, CENTER), (34, 33, 0, 100)),
        ((FIT, 200, 200, 100, 300, CENTER), (67, 67, 0, 100)),
        ((FILL, 40, 40, 80, 20, CENTER), (0, 40, 30, 50)),
        ((FILL, 40, 40, 80, 20, START), (0, 40, 0, 20)),
        ((FILL, 40, 40, 80, 20, END), (0, 40, 60, 80)),
        ((FILL, 40, 40, 20, 80, CENTER), (0, 40, 0, 20)),
        ((UNSCALED, 100, 100, 51, 31, CENTER), (25, 51, 0, 51)),
        ((UNSCALED, 100, 100, 31, 51, CENTER), (35, 31, 0, 31)),
        ((UNSCALED, 40, 80, 100, 30, END), (0, 40, 60, 100)),
        ((UNSCALED, 80, 40, 30, 100, START), (0, 30, 0, 30)),
        ((STRETCH, 100, 100, 300, 100, CENTER), (0, 100, 0, 300)),
        ((FIT, 57, 100, 1080, 1920, CENTER), (0, 57, 0, 1080)),
        ((FIT, 200, 112, 1920, 1080, CENTER), (0, 200, 0, 1920)),
        ((FIT, 100, 100, 99, 100, CENTER), (1, 99, 0, 99)),
        ((FIT, 4, 4, 21, 28, CENTER), (1, 3, 0, 21)),
    ]
    for args, (start, width, lo, hi) in rows:
        yield args, (start, width, lo * UNIT, hi * UNIT)


def nearest(value):
    return int(value + Fraction(1, 2))


def rational():
    # Ties, odd subtexel margins, the smallest crop and the largest products.
    for w, h, s, t in [
        (17, 5, 5, 2),
        (11, 19, 23, 13),
        (1, UNIT, UNIT, 1),
        (UNIT, 1, 1, UNIT),
        (UNIT, UNIT, UNIT, UNIT),
    ]:
        scales = Fraction(w, s), Fraction(h, t)
        for mode in (FIT, FILL, STRETCH, UNSCALED):
            width, visible = w, s * UNIT
            if mode == FIT:
                exact = s * min(scales)
                if w - exact >= 1:
                    width = max(1, nearest(exact))
            elif mode == FILL:
                visible = nearest(w * UNIT / max(scales))
            elif mode == UNSCALED:
                width = min(w, s)
                visible = width * UNIT
            for anchor in (START, CENTER, END):
                share = Fraction(anchor, 2)
                offset = nearest((w - width) * share)
                lo = nearest((s * UNIT - visible) * share)
                yield (mode, w, h, s, t, anchor), (offset, width, lo, lo + visible)


def cases():
    for args, vector in [*fixtures(), *rational()]:
        for field, expected in enumerate(vector):
            yield (*args, field), expected
    for index, top in enumerate((UNSCALED, UNIT, UNIT, UNIT, UNIT, END, 3)):
        low = 1 if 1 <= index <= 4 else 0
        for bad in (-(2**63), low - 1, top + 1, 2**63 - 1):
            args = [FIT, 100, 100, 100, 300, CENTER, 0]
            args[index] = bad
            yield tuple(args), -1


def test_image():
    queries = list(cases())
    for program in programs(HERE / "image.kn"):
        program.check("image", queries)
        print(f"{program.arch} image passed {len(queries)} cases")


if __name__ == "__main__":
    test_image()
