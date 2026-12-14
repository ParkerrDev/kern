"""Compare Kern with exact flex freezing and Rune's aspect-ratio examples."""

import sys
from fractions import Fraction
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

MAX_SIZE = (1 << 24) - 1
MAX_FACTOR = (1 << 11) - 1


def resolve(room, items):
    sizes = [item[0] for item in items]
    weights = [grow if room > sum(sizes) else basis * shrink
               for basis, _, _, grow, shrink in items]
    active = {i for i, weight in enumerate(weights) if weight}
    for _ in items:
        if not active:
            break
        unit = Fraction(room - sum(sizes), sum(weights[i] for i in active))
        proposed = {i: sizes[i] + unit * weights[i] for i in active}
        frozen = set()
        for i, goal in proposed.items():
            _, low, high, _, _ = items[i]
            if goal < low or goal > high:
                sizes[i] = max(low, min(goal, high))
                frozen.add(i)
        if not frozen:
            for i, goal in proposed.items():
                sizes[i] = goal
            break
        active -= frozen
    first = int(sizes[0] + Fraction(1, 2))
    return first, int(sum(sizes)) - first


def lines():
    # rune-taffy/src/tests.rs, make_row. The column consumes 20 points of
    # padding and the row another 16 before laying out an icon and label.
    for viewport in (360, 280):
        yield viewport - 36, 6, (16, 0, MAX_SIZE, 0, 0), (0, 0, MAX_SIZE, 1, 1)

    pairs = [
        ((30, 24, 32, 3, 2), (60, 10, 98, 1, 5)),
        ((60, 13, 92, 3, 7), (30, 27, 35, 7, 2)),
        ((45, 0, 100, 1, 1), (45, 0, 100, 1, 1)),
        ((20, 0, 100, 0, 2), (70, 0, 100, 3, 0)),
        ((0, 0, 100, 0, 1), (90, 10, 100, 2, 0)),
    ]
    for a, b in pairs:
        for room in (-6, 0, 35, 72, 89, 90, 91, 120, 185):
            yield room + 6, 6, a, b

    large = (MAX_SIZE, 0, MAX_SIZE, MAX_FACTOR, MAX_FACTOR)
    for parent, gap in ((MAX_SIZE, 0), (0, MAX_SIZE), (1, 0)):
        yield parent, gap, large, large
    yield MAX_SIZE, 0, (0, 0, MAX_SIZE, MAX_FACTOR, 0), (0, 0, MAX_SIZE, 1, 0)

    rng = Random(6310)

    def item():
        low, base, high = sorted(rng.randrange(MAX_SIZE + 1) for _ in range(3))
        return base, low, high, rng.randrange(MAX_FACTOR + 1), rng.randrange(MAX_FACTOR + 1)

    for _ in range(64):
        yield rng.randrange(MAX_SIZE + 1), rng.randrange(1024), item(), item()


def invalid(request, limits, conflicts):
    for i, (low, high) in enumerate(limits):
        for bad in (-(2**63), low - 1, high + 1, 2**63 - 1):
            args = list(request)
            args[i] = bad
            yield tuple(args), -1
    for index, bad in conflicts:
        args = list(request)
        args[index] = bad
        yield tuple(args), -1


def test_flex():
    child = [(0, MAX_SIZE)] * 3 + [(0, MAX_FACTOR)] * 2
    cases = list(invalid(
        (70, 2, 30, 10, 40, 2, 3, 34, 11, 43, 1, 4, 0),
        [(0, MAX_SIZE)] * 2 + child * 2 + [(0, 1)],
        [(2, 9), (2, 41), (7, 10), (7, 44)],
    ))
    for parent, gap, a, b in lines():
        for i, size in enumerate(resolve(parent - gap, [a, b])):
            cases.append(((parent, gap, *a, *b, i), size))
    for program in programs(HERE / "flex.kn"):
        program.check("flex", cases)
        print(f"{program.arch} flex passed {len(cases)} cases")


def aspect():
    # rune-taffy/src/aspect_tests.rs. Clip and Visible keep the automatic
    # minimum. Hidden makes the child a scroll container and drops it.
    yield (0, 0, 400, 0, 64, 0, -1, 600, 0, 1, 1, -1, 0), (64, 64)
    yield (1, 0, 400, 0, 64, 0, -1, 500, 0, 2, 1, -1, 0), (128, 64)
    yield (0, 1, 400, 0, 64, 28, -1, 600, 28, 2, 1, -1, 0), (92, 60)
    yield (1, 1, 400, 0, 64, 20, -1, 500, 20, 2, 1, -1, 0), (148, 84)
    yield (0, 0, 400, 0, 64, 0, -1, 40, 0, 1, 1, 0, 0), (64, 40)
    yield (0, 0, 400, 0, 64, 0, -1, 600, 0, 1, 1, 0, 0), (64, 64)
    yield (0, 0, 400, 0, 64, 0, -1, 600, 0, 1, 1, 0, 1), (64, 0)

    yield (0, 0, 1, 0, 3, 9, -1, 99, 2, 2, 1, -1, 0), (9, 5)
    yield (1, 0, 5, 9, 40, 2, 20, 23, 27, 3, 2, -1, 0), (27, 9)
    yield (1, 1, 5, 9, 40, 2, 10, 23, 27, 3, 2, 11, 0), (38, 11)
    yield (0, 1, MAX_SIZE, 0, MAX_SIZE, 1, -1, MAX_SIZE, 3, 1, 65535, -1, 0), (
        MAX_SIZE + 1, MAX_SIZE + 3)


def test_aspect():
    flag, length, auto, ratio = (0, 1), (0, MAX_SIZE), (-1, MAX_SIZE), (1, 65535)
    cases = list(invalid(
        (1, 0, 50, 6, 70, 8, -1, 99, 0, 2, 3, 0, 1, 0),
        [flag, flag, length, length, length, length, auto, length, length,
         ratio, ratio, auto, flag, flag],
        [(3, 71), (6, 100)],
    ))
    for args, sizes in aspect():
        for axis, size in enumerate(sizes):
            cases.append(((*args, axis), size))
    for program in programs(HERE / "aspect.kn", main=(HERE / "measure.kn").read_bytes()):
        program.check("aspect", cases)
        print(f"{program.arch} aspect passed {len(cases)} cases")


if __name__ == "__main__":
    test_flex()
    test_aspect()
