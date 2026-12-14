"""Check measured line fits against Rune and an exact rational model."""

import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs

ERROR = -(1 << 63)
MAX = (1 << 63) - 1
FIT = HERE / "fit.kn"


def upstream():
    # Rune solve() at 6310d142, fixtures in rune-justify/src/tests.rs.
    # Convert pixel outputs to tenths and total the spacing over a line.
    for args, expected in (
        # "aaa bbb ccccccc", balanced and strict. The last word stays ragged.
        ((520, 700, 1, 24, 10, 0, 0), (0, 3, 1, 180, 0)),
        ((520, 700, 1, 24, 10, 0, 1), (156, 3, 0, 24, 0)),
        ((560, 700, 0, 24, 10, 0, 2), (0, 1, 0, 0, 0)),
        ((560, 700, 0, 24, 10, 0, 3), (0, 1, 0, 0, 0)),
        ((520, 700, 1, 24, 10, 21, 0), (0, 3, 1, 159, 21)),
        # "aaa bbb" at 50 px with strict, extra shrink and default tracking.
        ((520, 500, 1, 24, 10, 0, 3), (-10, 0, 0, -10, 0)),
        ((520, 500, 1, 24, 20, 0, 2), (0, 0, 0, -20, 0)),
        ((520, 500, 1, 24, 10, 21, 2), (0, 0, 0, Fraction(-200, 31), Fraction(-420, 31))),
        # "tiny extraordinarilylongword tiny" at 40 px.
        ((320, 400, 0, 24, 10, 0, 0), (80, 3, 0, 0, 0)),
        ((1840, 400, 0, 24, 10, 0, 0), (-1440, 0, 0, 0, 0)),
        ((1840, 400, 0, 24, 10, 69, 0), (-1371, 0, 0, 0, -69)),
        ((320, 400, 0, 24, 10, 0, 2), (0, 1, 0, 0, 0)),
        # "word." at 32 px with none, half and all of the period hanging.
        ((400, 320, 0, 24, 10, 0, 2), (-80, 0, 0, 0, 0)),
        ((400, 360, 0, 24, 10, 0, 2), (-40, 0, 0, 0, 0)),
        ((400, 400, 0, 24, 10, 0, 2), (0, 1, 0, 0, 0)),
        # The unbreakable code span contributes one of three adjustable gaps.
        ((760, 800, 3, 24, 10, 0, 0), (0, 2, 0, 40, 0)),
    ):
        yield from fields(args, *expected)


def fields(args, residual, fitness, relaxed, words, letters):
    n, t, gaps, stretch, shrink, tracking, _ = args
    denominator = max(1, gaps * (shrink if n > t else stretch) + tracking)
    values = residual, fitness, relaxed, words * denominator, letters * denominator, denominator
    for field, value in enumerate(values):
        if int(value) != value:
            raise AssertionError((args, field, value))
        yield (*args, field), int(value)


def reference(args):
    n, t, gaps, stretch, shrink, tracking, mode = args
    delta = 0 if mode >= 2 and n <= t else t - n
    spaces = gaps * (shrink if delta < 0 else stretch)
    capacity = spaces + tracking
    ratio = Fraction(delta, capacity) if capacity else (2 if delta > 0 else -2 if delta < 0 else 0)
    fitness = 0 if ratio < Fraction(-1, 2) else 1 if ratio <= Fraction(1, 2) else 2 if ratio <= 1 else 3
    proportion = min(1, max(-1, ratio)) if capacity else 0
    letters = tracking * proportion
    words = spaces * proportion
    adjusted = max(-gaps * shrink, delta - letters) if mode in (0, 2) and gaps else words
    yield from fields(args, delta - adjusted - letters, fitness, int(adjusted != words), adjusted, letters)


def limits():
    for d in (-21, -20, -11, -10, -9, 0, 9, 10, 11, 19, 20, 21):
        yield from reference((100, 100 + d, 2, 7, 7, 6, 1))
    for mode in range(4):
        for n, t in ((0, 10**9), (10**9, 1)):
            yield from reference((n, t, 10000, 100000, 100000, 10**9, mode))
            yield from reference((n, t, 10000, 0, 0, 0, mode))
    rng = Random(71)
    for _ in range(32):
        yield from reference((rng.randrange(200), rng.randrange(1, 200), rng.randrange(7),
                              rng.randrange(15), rng.randrange(15), rng.randrange(50), rng.randrange(4)))

    base = (90, 100, 3, 10, 5, 6, 1, 3)
    for i, high in enumerate((10**9, 10**9, 10000, 100000, 100000, 10**9, 3, 5)):
        for bad in (ERROR, 0 if i == 1 else -1, high + 1, MAX):
            yield (*base[:i], bad, *base[i + 1:]), ERROR


def reject_mutants():
    source = FIT.read_text() + (HERE / "main.kn").read_text()
    with TemporaryDirectory() as directory:
        path = Path(directory) / "incorrect.kn"
        for original, changed in (
            ("mode == 0", "mode <= 1"),
            ("2 * delta < -capacity", "2 * delta <= -capacity"),
            ("used * tracking", "used * 0"),
            ("mode >= 2", "mode == 3"),
        ):
            path.write_text(source.replace(original, changed, 1))
            result = subprocess.run([ROOT / "kern-cross", "check", path, "--strict",
                                     "--laws", FIT.with_suffix(".laws.kn")],
                                    check=False, capture_output=True, timeout=20)
            if result.returncode != 1 or b"E34 law is false" not in result.stderr:
                raise AssertionError((changed, result.stderr))


def test_justify():
    cases = [*upstream(), *limits()]
    for program in programs(FIT):
        program.check("fit_line", cases)
        print(f"{program.arch} passed {len(cases)} line fitting checks")
    reject_mutants()


if __name__ == "__main__":
    test_justify()
