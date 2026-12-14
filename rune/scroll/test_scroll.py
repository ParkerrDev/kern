"""Check measured Rune row placement on both Kern targets."""

import sys
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

REVEAL, CENTER, UNLESS_VISIBLE = range(3)
MAX = 2**31 - 1
LOW, HIGH = -(2**63), 2**63 - 1


def fixtures():
    # Rune edge.rs, reveal_leaves_the_margin_unless_the_row_cannot_fit_it.
    for offset, top, height, margin, expected in [
        (100, 300, 20, 0, 120),
        (100, 300, 20, 24, 144),
        (100, 90, 20, 24, 66),
        (100, 150, 20, 24, 100),
        (100, 300, 180, 24, 290),
        (100, 300, 500, 24, 600),
        (600, 300, 500, 24, 600),
        (400, 300, 500, 24, 400),
        (700, 300, 500, 24, 300),
    ]:
        yield (REVEAL, offset, top, height, 1200, 200, margin, 0, 200, 0), expected

    # Rune reveal_tests.rs, visual_viewport_and_keyboard_inset.
    # A keyboard covers the bottom 300 points. Tab moves from row 6 to 7.
    yield (REVEAL, 0, 400, 40, 1200, 600, 0, 0, 300, 0), 140
    yield (CENTER, 0, 400, 40, 1200, 600, 0, 0, 300, 0), 270
    yield (UNLESS_VISIBLE, 0, 400, 40, 1200, 600, 0, 0, 300, 0), 270
    yield (REVEAL, 0, 240, 40, 1200, 600, 0, 0, 300, 0), 0
    yield (REVEAL, 0, 280, 40, 1200, 600, 0, 0, 300, 0), 20
    yield (REVEAL, 0, 320, 40, 1200, 500, 0, -100, 250, 0), 110

    # Shifted visual band and a sticky header partly or entirely above it.
    yield (REVEAL, 200, 240, 40, 1200, 600, 0, 160, 460, 0), 80
    yield (REVEAL, 80, 480, 40, 1200, 600, 0, 160, 460, 0), 80
    yield (REVEAL, 80, 600, 40, 1200, 600, 0, 160, 460, 0), 180
    yield (UNLESS_VISIBLE, 400, 440, 40, 1200, 600, 0, 160, 460, 0), 150
    yield (REVEAL, 420, 440, 40, 1240, 600, 0, 100, 500, 40), 340
    yield (REVEAL, 420, 440, 40, 1240, 600, 0, 20, 500, 40), 400

    # An empty intersection falls back to layout. Twelve points still count.
    for start, end in [(0, 0), (0, -300), (200, 200), (400, 200), (LOW, HIGH)]:
        yield (REVEAL, 0, 800, 40, 1200, 600, 0, start, end, 0), 240
    yield (REVEAL, 0, 400, 40, 1200, 600, 0, 0, 12, 0), 428

    # Odd slack, tolerance, actual overflow limit and content fitting the viewport.
    yield (CENTER, 0, 300, 19, 1200, 200, 0, 0, 200, 0), 209
    yield (REVEAL, 210, 300, 19, 1200, 200, 100, 0, 200, 0), 209
    yield (UNLESS_VISIBLE, 210, 300, 19, 1200, 200, 100, 0, 200, 0), 210
    yield (REVEAL, 0, 1160, 40, 1200, 600, 0, 0, 300, 0), 600
    yield (CENTER, 0, 60, 40, 100, 600, MAX, 0, 10, 0), 0
    yield (CENTER, 0, MAX - 1, 1, MAX, 1, MAX, LOW, HIGH, 0), MAX - 1


def placement(mode, offset, top, height, content, viewport, margin, start, end, cover):
    # Rune's floating point geometry and placement before snapping.
    start, end = max(start, 0), min(end, viewport)
    if start >= end:
        start, end = 0, viewport
    sticky = max(0, cover - start)
    top -= start + sticky
    height += sticky
    visible = end - start
    slack = max((visible - height) / 2, 0)
    margin = min(slack, margin)
    first, last = top - margin, top + height + margin
    target = offset
    if first <= offset and last >= offset + visible:
        pass
    elif first < offset:
        target = first
    elif last > offset + visible:
        target = last - visible
    limit = max(0, content - viewport)
    target = min(max(target, 0), limit)
    if mode == CENTER or (mode == UNLESS_VISIBLE and abs(target - offset) > 0.5):
        target = min(max(top - slack, 0), limit)
    return int(target)


def samples():
    rng = Random(6310)
    for _ in range(64):
        viewport = rng.randint(1, 600)
        content = rng.randint(1, 2400)
        offset = rng.randint(0, max(0, content - viewport))
        height = rng.randint(1, min(content, 500))
        top = rng.randint(0, content - height)
        margin = rng.randint(0, 48)
        start, end = rng.randint(-100, 160), rng.randint(1, viewport)
        cover = rng.randint(0, min(60, viewport))
        for mode in range(3):
            args = (
                mode,
                offset,
                top,
                height,
                content,
                viewport,
                margin,
                start,
                end,
                cover,
            )
            yield args, placement(*args)


def invalid():
    for index, low, high in [
        (0, 0, 2),
        (1, 0, 600),
        (2, 0, 1160),
        (3, 1, 800),
        (4, 440, MAX),
        (5, 1, MAX),
        (6, 0, MAX),
        (9, 0, 600),
    ]:
        for bad in (LOW, low - 1, high + 1, HIGH):
            args = [REVEAL, 0, 400, 40, 1200, 600, 0, 0, 300, 0]
            args[index] = bad
            yield tuple(args), -1


def test_scroll():
    fixed, varied, bad = list(fixtures()), list(samples()), list(invalid())
    repeat = [((args[0], result, *args[2:]), result) for args, result in fixed]
    for program in programs(HERE / "scroll.kn"):
        program.check("scroll", fixed + repeat + varied + bad)
        print(
            f"{program.arch} scroll passed {len(fixed)} fixtures and repeats, "
            f"{len(varied)} sampled placements and {len(bad)} invalid requests"
        )


if __name__ == "__main__":
    test_scroll()
