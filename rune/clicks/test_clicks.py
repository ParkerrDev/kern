"""Replay upstream Rune's click runs through the Kern kernel.

reference.txt comes from replay.rs at the pinned revision: presses, moves,
releases and secondary clicks on two `on_drag` pads, in 1/64 point and
microseconds on the runtime's own clock.

  p now x y pad clicks   a primary press: the pad whose drag went down
                         (0 for none) and Drag::clicks on Phase::Down
  m x y                  a move while held
  u x y                  the release
  s now x y              a secondary press and release

The host loop below keeps the run and the held press. It asks Kern for the
count of each press and whether a held press has dragged, ends the run on a
press that reached no pad, on releasing a press that dragged and on a
secondary click, and must match every count Rune reported.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

INTERVAL = 500000
BIG = 1 << 40
LATE = 1 << 50
INVALID = [
    (0, -1, 0, 0, 0, 0, 1, 0, 0, 0, INTERVAL), (0, (1 << 20) + 1, 1, 0, 0, 0, 1, 0, 0, 0, INTERVAL),
    (0, 1, -1, 0, 0, 0, 1, 0, 0, 0, INTERVAL), (0, 1, 1 << 31, 0, 0, 0, 1, 0, 0, 0, INTERVAL),
    (0, 1, 1, LATE + 1, 0, 0, 1, 0, 0, 0, INTERVAL), (0, 1, 1, 0, BIG + 1, 0, 1, 0, 0, 0, INTERVAL),
    (0, 1, 1, 0, 0, -BIG - 1, 1, 0, 0, 0, INTERVAL), (0, 1, 1, 0, 0, 0, -1, 0, 0, 0, INTERVAL),
    (0, 1, 1, 0, 0, 0, 1, -LATE - 1, 0, 0, INTERVAL), (0, 1, 1, 0, 0, 0, 1, 0, BIG + 1, 0, INTERVAL),
    (0, 1, 1, 0, 0, 0, 1, 0, 0, -BIG - 1, INTERVAL), (0, 1, 1, 0, 0, 0, 1, 0, 0, 0, 49999),
    (0, 1, 1, 0, 0, 0, 1, 0, 0, 0, 5000001), (1, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0),
    (1, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0), (1, BIG + 1, 0, 0, 0, 0, 0, 0, 0, 0, 0),
    (1, 0, 0, 0, 0, -BIG - 1, 0, 0, 0, 0, 0),
]


def scenes():
    out = []
    for line in (HERE / "reference.txt").read_text().splitlines():
        fields = line.split()
        if fields[0] == "scene":
            out.append([])
        else:
            out[-1].append((fields[0], *map(int, fields[1:])))
    return out


def replay(program, scene):
    """Plays one scene and returns (presses, ended by a drag, ended by empty or secondary)."""
    count = was = at = ax = ay = 0
    held = None
    presses = dragged = other = 0
    for step in scene:
        if step[0] == "p":
            _, now, x, y, pad, clicks = step
            got = program.value(0, count, was, at, ax, ay, pad, now, x, y, INTERVAL)
            assert got == clicks, f"{program.arch} press {step}: {got}"
            if got == 0:
                other += count > 0
                count = 0
            else:
                count, was, at, ax, ay = got, pad, now, x, y
            held = (x, y, 0)
            presses += 1
        elif step[0] in "mu":
            _, x, y = step
            moved = program.value(1, held[0], held[1], held[2], x, y, 0, 0, 0, 0, 0)
            assert moved in (0, 1), f"{program.arch} move {step}: {moved}"
            held = (held[0], held[1], moved)
            if step[0] == "u":
                if moved and count:
                    dragged += 1
                    count = 0
                held = None
        else:
            other += count > 0
            count = 0
    return presses, dragged, other


def main():
    runs = programs(HERE / "clicks.kn")
    all_scenes = scenes()
    for program in runs:
        program.check("invalid", [(case, -1) for case in INVALID])
        chosen = all_scenes if program.arch == "x86_64" else all_scenes[::8]
        with ThreadPoolExecutor(8) as pool:
            totals = list(pool.map(lambda s: replay(program, s), chosen))
        presses = sum(t[0] for t in totals)
        dragged = sum(t[1] for t in totals)
        other = sum(t[2] for t in totals)
        print(f"{program.arch} clicks matched {presses} presses in {len(chosen)} scenes "
              f"({dragged} runs ended by a drag, {other} by another press)")


if __name__ == "__main__":
    main()
