"""Check Rune's centered pair and equal fraction grid fixtures on both Kern targets."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

CENTER, PAIR, SIZE, START = range(4)
MAX_LENGTH = 2**31 - 1
INVALID = -(2**63)


def positions():
    # Rune examples/hello/src/main.rs, type_::TITLE at 13 pt with 1.25 line height.
    # A 320 by 200 pt centered column, 16 pt gap, 38 by 22 pt switch.
    yield (CENTER, 3_200_000, 380_000, 0, 0, 0), 1_410_000
    yield (PAIR, 2_000_000, 162_500, 160_000, 220_000, 0), 728_750
    yield (PAIR, 2_000_000, 162_500, 160_000, 220_000, 1), 1_051_250

    # No space, odd spare units, measured overflow and a combined extent over i32.
    for parent, extent, start in [(0, 0, 0), (12, 5, 3), (5, 12, -3)]:
        yield (CENTER, parent, extent, 0, 0, 0), start
    for dims, starts in [
        ((100, 30, 5, 65), (0, 35)),
        ((100, 30, 5, 20), (22, 57)),
        ((40, 30, 5, 20), (-7, 28)),
        ((MAX_LENGTH,) * 4, (-MAX_LENGTH, MAX_LENGTH)),
    ]:
        for index, start in enumerate(starts):
            yield (PAIR, *dims, index), start


def tracks():
    # Rune crates/rune/src/runtime/grid_tracks_tests.rs has the same axis
    # inputs and outputs for columns_take_their_share_above_their_minimum
    # and rows_take_their_share_above_their_minimum.
    for dims, sizes, starts in [
        ((400, 200, 0, 40), (200, 160, 40), (0, 200, 360)),
        ((400, 0, 200, 40), (160, 200, 40), (0, 160, 360)),
        ((400, 20, 90, 40), (180, 180, 40), (0, 180, 360)),
        ((401, 0, 0, 40), (180, 181, 40), (0, 180, 361)),
        ((401, 181, 0, 40), (181, 180, 40), (0, 181, 361)),
        ((90, 60, 50, 20), (60, 50, 20), (0, 60, 110)),
        ((5, 0, 0, 10), (0, 0, 10), (0, 0, 0)),
        ((0, 0, 0, 0), (0, 0, 0), (0, 0, 0)),
        ((MAX_LENGTH,) * 4, (MAX_LENGTH,) * 3, (0, MAX_LENGTH, 2 * MAX_LENGTH)),
    ]:
        for index in range(3):
            yield (SIZE, *dims, index), sizes[index]
            yield (START, *dims, index), starts[index]


def invalid():
    for index, limit in enumerate(
        (START, MAX_LENGTH, MAX_LENGTH, MAX_LENGTH, MAX_LENGTH, 2)
    ):
        for bad in (INVALID, -1, limit + 1, 2**63 - 1):
            args = [SIZE, 400, 200, 0, 40, 1]
            args[index] = bad
            yield tuple(args), INVALID
    yield (PAIR, 100, 10, 20, 15, 2), INVALID
    yield (CENTER, 100, 10, 1, 0, 0), INVALID
    yield (CENTER, 100, 10, 0, 1, 0), INVALID
    yield (CENTER, 100, 10, 0, 0, 1), INVALID


def test_layout():
    cases = [*positions(), *tracks(), *invalid()]
    for program in programs(HERE / "layout.kn"):
        program.check("layout", cases)
        print(f"{program.arch} layout passed {len(cases)} cases")


if __name__ == "__main__":
    test_layout()
