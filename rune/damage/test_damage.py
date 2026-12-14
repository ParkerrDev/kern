"""Check retained-frame scroll copies against a pixel oracle on both targets."""

import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

MAX = 2**32 - 1


def requests(move, strips):
    for slot, field in product(range(4), range(5)):
        rectangle = strips[slot] if slot < len(strips) else (0, 0, 0, 0)
        yield (*move, slot, field), (*rectangle, len(strips))[field]


def rasterize(move):
    w, h, _, _, x, y, width, height = move
    groups = [[], [], [], []]
    for u, v in product(range(w), range(h)):
        if v < y:
            groups[0].append((u, v))
        elif v >= y + height:
            groups[1].append((u, v))
        elif u < x:
            groups[2].append((u, v))
        elif u >= x + width:
            groups[3].append((u, v))
    strips = []
    for group in groups:
        if group:
            xs, ys = zip(*group)
            strips.append((min(xs), min(ys), len(set(xs)), len(set(ys))))
    return strips


def strip_cases():
    # Upstream ScrollBlit fixtures include a full-width pane and a corner.
    for move in [
        (64, 48, 12, 14, 10, 8, 40, 30),
        (64, 48, 0, 8, 0, 0, 64, 40),
        (64, 48, 8, 0, 0, 0, 56, 48),
        (64, 48, 0, 0, 8, 0, 56, 48),
        (64, 48, 6, 12, 10, 12, 54, 36),
    ]:
        yield from requests(move, rasterize(move))

    # Every pattern of missing strips except the immovable full viewport.
    for left, right, top, bottom in product(range(2), repeat=4):
        if left or right or top or bottom:
            src = (0, 0) if left or top else (right, bottom)
            move = (7, 5, *src, left, top, 7 - left - right, 5 - top - bottom)
            yield from requests(move, rasterize(move))

    yield from requests(
        (MAX, MAX, 0, 0, MAX - 1, MAX - 1, 1, 1),
        [(0, 0, MAX, MAX - 1), (0, MAX - 1, MAX - 1, 1)],
    )


def rejected(args, limits):
    for i, (low, high) in enumerate(limits):
        for bad in (-(2**63), low - 1, high + 1, 2**63 - 1):
            yield (*args[:i], bad, *args[i + 1 :]), -1


def invalid_moves():
    yield from rejected(
        (64, 48, 12, 14, 10, 8, 40, 30, 1, 2),
        [
            (52, MAX),
            (44, MAX),
            (0, 24),
            (0, 18),
            (0, 24),
            (0, 18),
            (1, 52),
            (1, 34),
            (0, 3),
            (0, 4),
        ],
    )
    yield (64, 48, 10, 8, 10, 8, 40, 30, 0, 4), -1
    yield (MAX, MAX, MAX, 0, 0, 0, 1, 1, 0, 4), -1
    yield (MAX, MAX, 0, 0, 0, MAX, 1, 1, 0, 4), -1


def pixels(x, y, w, h):
    return set(product(range(x, x + w), range(y, y + h)))


def coverage_cases():
    strips = [
        (0, 40, 64, 8),
        (4, 42, 32, 4),
        (56, 8, 8, 30),
        (0, 38, 64, 10),
        (0, 0, 10, 40),
    ]
    for strip, dirty in product(strips, [(0, 40, 64, 8), (56, 0, 8, 48)]):
        yield (*strip, *dirty), int(pixels(*strip) <= pixels(*dirty))
    for dx, dy, dw, dh in product((1, 2, 3), (1, 2, 3), (0, 2, 3, 4), (0, 2, 3, 4)):
        dirty = (dx, dy, dw, dh)
        yield (2, 2, 3, 3, *dirty), int(pixels(2, 2, 3, 3) <= pixels(*dirty))
    yield (MAX - 1, MAX - 1, 1, 1, MAX - 2, MAX - 2, MAX, MAX), 1
    yield (MAX - 1, MAX - 1, 1, 1, MAX, MAX, MAX, MAX), 0
    yield from rejected(
        (2, 2, 3, 3, 0, 0, 5, 5),
        [(0, MAX - 3)] * 2 + [(1, MAX - 2)] * 2 + [(0, MAX)] * 4,
    )


def test_damage():
    strips = [*strip_cases(), *invalid_moves()]
    for program in programs(HERE / "blit.kn"):
        program.check("scroll_strip", strips)
        print(f"{program.arch} scroll_strip passed {len(strips)} checks")

    covered = list(coverage_cases())
    main = b"fn main(x,y,w,h,u,v,a,b) = strip_covered(x,y,w,h,u,v,a,b)\n"
    for program in programs(HERE / "blit.kn", laws=HERE / "covered.laws.kn", main=main):
        program.check("strip_covered", covered)
        print(f"{program.arch} strip_covered passed {len(covered)} checks")


if __name__ == "__main__":
    test_damage()
