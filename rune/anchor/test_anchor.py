"""Replay upstream Rune's anchored overlay placement through the Kern kernel.

reference.txt holds 4,200 placements from anchor_position, fit_bound and
cross_fit_bound, copied verbatim from the pinned revision into replay.rs.
The last 1,200 put each flip, alignment and fit test exactly on its edge.
Each line gives side, alignment, gap, margin, round, the target rectangle,
the overlay size, the bounds, then the placed x and y, the resolved side
and alignment, and both fit bounds (-1 when the overlay already fits).
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

BAD = -4611686018427387904
VALID = (0, 0, 64, 512, 0, 0, 0, 640, 320, 1280, 960, -6400, -6400, 6400, 6400)
INVALID = [
    (4, *VALID[1:], 0), (-1, *VALID[1:], 0), (0, 3, *VALID[2:], 0),
    (*VALID[:4], 2, *VALID[5:], 1), (*VALID, 5), (*VALID, -1),
    (*VALID[:9], -64, *VALID[10:], 2), (*VALID[:10], 1099511627777, *VALID[11:], 3),
    (*VALID[:5], 1099511627777, *VALID[6:], 0), (*VALID[:14], -1099511627777, 4),
    (0, 0, 1099511627777, *VALID[3:], 1), (0, 4, *VALID[2:], 4),
]


def load():
    cases = []
    for line in (HERE / "reference.txt").read_text().splitlines():
        v = list(map(int, line.split()))
        inputs, (x, y, side, align, fit, cross) = v[:15], v[15:]
        cases.append((inputs, (x, y, 3 * side + align, fit, cross)))
    return cases


def calls(program, cases):
    jobs = [(*inputs, f) for inputs, _ in cases for f in range(5)]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda args: program.value(*args), jobs))
    for n, (inputs, expected) in enumerate(cases):
        result = tuple(got[5 * n: 5 * n + 5])
        assert result == expected, (program.arch, inputs, result, expected)
    return len(jobs)


def test_anchor():
    cases = load()
    flips = sum(1 for inputs, out in cases if out[2] // 3 != inputs[0])
    swaps = sum(1 for inputs, out in cases if out[2] % 3 != inputs[1])
    for program in programs(HERE / "anchor.kn", build_timeout=600):
        program.check("rejected", [(args, BAD) for args in INVALID])
        sample = cases if program.arch == "x86_64" else cases[::8]
        count = calls(program, sample)
        print(f"{program.arch} anchor matched {count} fields of {len(sample)} upstream placements "
              f"({flips} side flips, {swaps} alignment flips in the full set) and "
              f"{len(INVALID)} rejections")


if __name__ == "__main__":
    test_anchor()
