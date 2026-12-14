"""Run Rune display snapping against an exact rational oracle on both CPUs."""

import sys
from fractions import Fraction
from itertools import product
from math import ceil, floor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

LOW, HIGH = -(2**31), 2**31 - 1
ERROR, MAXIMUM = -(2**63), 2**63 - 1
PIXEL = 10_000 * 480


def units(p, scale, grid):
    ratio = Fraction(scale, 480) if scale > 0 else 1
    value = Fraction(p, 10_000) * ratio
    if grid:
        steps = value * grid
        halfway = Fraction(1, 2)
        nearest = ceil(steps - halfway) if value < 0 else floor(steps + halfway)
        value = Fraction(nearest, grid)
    return value * PIXEL


def translations():
    # Bracket a half pixel at 1.25x and half a 1/64 step at 1.5625x.
    samples = [
        (480, 1_051_250), (600, 4000), (600, 3999), (600, 4001),
        (720, 114_468), (750, 49), (750, 50), (750, 51), (960, 2500),
        (1, 37_500), (0, 5000), (ERROR, 5000), (7680, HIGH),
    ]
    for (p, scale), policy, moving in product(
        [(sign * value, scale) for scale, value in samples for sign in (-1, 1)]
        + [(LOW, 7680), (0, 480)], range(3), range(2)
    ):
        grid = (64 if moving else 1, 64, 0)[policy]
        yield (p, scale, policy, moving), units(p, scale, grid)


def axes():
    for first, last, scale in [
        (LOW, HIGH, 7680), (HIGH, LOW, 7680), (LOW, LOW, 0),
        (-50, 50, 750), (-49, 49, 750), (-20, 15, 480),
        (-20, -100, ERROR), (-123_456, 456_789, 640),
        (1_051_250, 1_271_250, 600), (0, 10_000, 1200),
    ]:
        start = units(first, scale, 64)
        end = max(start, units(last, scale, 64))
        for field, expected in enumerate((start, end - start, end)):
            yield (first, last, scale, field), expected

    # Rune motion's stationary_bottom_edge_never_moves. With some moving tops
    # rounding the height would place the bottom one grid step too low.
    bottom = 2_003_000
    fixed = units(bottom, 960, 64)
    for i in (0, 1, 2, 3, 10, 37, 191, 512, 999):
        top = 100_000 + i * 137
        yield (top, bottom, 960, 1), fixed - units(top, 960, 64)


def invalid(axes_mode):
    bounds = [(LOW, HIGH), (LOW, HIGH), (ERROR, 7680), (0, 2)] if axes_mode else [
        (LOW, HIGH), (ERROR, 7680), (0, 2), (0, 1)]
    for field, (low, high) in enumerate(bounds):
        for value in (ERROR, low - 1, high + 1, MAXIMUM):
            if ERROR <= value <= MAXIMUM and not low <= value <= high:
                args = [0, 10_000, 480, 1] if axes_mode else [0, 480, 0, 1]
                args[field] = value
                yield tuple(args), ERROR


def test_scale():
    for name, valid in (("translation", translations()), ("axis", axes())):
        cases = [*valid, *invalid(name == "axis")]
        source = f"fn main(a,b,c,d) = display_{name}(a,b,c,d)\n".encode()
        for program in programs(HERE / "scale.kn", laws=HERE / f"{name}.laws.kn", main=source):
            program.check(name, cases)
            print(f"{program.arch} display {name} passed {len(cases)} cases")


if __name__ == "__main__":
    test_scale()
