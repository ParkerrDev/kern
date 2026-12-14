"""Check Rune's circular box and normal byte blending on both Kern targets."""

import math
import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

EXTREMES = (-(2**63), 2**63 - 1)


def covered(x, y, w, h, r):
    # rune-ref shader::box_cov at the 50% threshold. Evaluate the distance
    # in double precision to compare geometry independently of f32 rounding.
    if r == 0:
        return int(0 <= x < w and 0 <= y < h)
    r = min(r, w / 2, h / 2)
    qx = abs(x + 0.5 - w / 2) - w / 2 + r
    qy = abs(y + 0.5 - h / 2) - h / 2 + r
    sd = min(0, max(qx, qy)) + math.hypot(max(0, qx), max(0, qy)) - r
    return int(sd <= 0)


def pixels():
    # Sweep small masks and their one-pixel margins, including an odd capsule.
    for w, h, r in [(1, 1, 0), (2, 3, 0), (6, 4, 2), (5, 7, 99)]:
        for x, y in product(range(-1, w + 1), range(-1, h + 1)):
            yield x, y, w, h, r

    # Sample the Hello switch and knob, including reflected corners.
    for w, h, r in [(38, 22, 11), (18, 18, 9)]:
        for x, y in product((0, 1, r // 2, r - 1), (0, 1, r // 2, r)):
            for px, py in product((x, w - 1 - x), (y, h - 1 - y)):
                yield px, py, w, h, r

    # Straddle a large circle close to the 3:4:5 direction.
    for x in (199999, 200000):
        yield x, 100000, 1000000, 1000000, 1000000
    for extreme in EXTREMES:
        yield extreme, 0, 1, 1, 0
        yield 0, extreme, 1, 1, 1


def inside_cases():
    for args in pixels():
        yield args, covered(*args)
    for invalid in (*EXTREMES, -1, 0, 1000001):
        yield (0, 0, invalid, 1, 0), -1
        yield (0, 0, 1, invalid, 0), -1
        if invalid != 0:
            yield (0, 0, 1, 1, invalid), -1


def over_cases():
    # rune-core BlendMode::Normal, blend_bgra_u8 on quantized inputs.
    for a in (0, 1, 63, 127, 128, 192, 254, 255):
        for s, d in product(sorted({0, a // 2, a}), (0, 1, 127, 128, 254, 255)):
            yield (s, a, d), round(s + d * (1 - a / 255))
    for invalid in (*EXTREMES, -1, 256):
        yield (invalid, 255, 0), -1
        yield (0, invalid, 0), -1
        yield (0, 0, invalid), -1
    yield (129, 128, 0), -1


def test_paint():
    for name, args, cases in [
        ("inside", "x, y, w, h, r", list(inside_cases())),
        ("over", "s, a, d", list(over_cases())),
    ]:
        main = f"\nfn main({args}) = {name}({args})\n".encode()
        for program in programs(HERE / "paint.kn", laws=HERE / f"{name}.laws.kn", main=main):
            program.check(name, cases)
            print(f"{program.arch} {name} passed {len(cases)} checks")


if __name__ == "__main__":
    test_paint()
