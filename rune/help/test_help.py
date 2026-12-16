"""Replay upstream Rune's tooltip timing through the Kern kernel.

reference.txt comes from replay.rs at the pinned revision, in 1/64 point and
microseconds on the runtime's own clock:

  scene n skip delay_c   a new runtime with the look's skip delay and C's delay
  m x y                  the pointer moves
  p                      a press and release where the pointer last moved
  w                      a wheel step
  l                      the pointer leaves the window
  o 0|1                  F is held open (El::help_open) or let go
  v 0|1                  a pressable element covers C's right half, or goes
  d delay                C's delay changes
  f now tip              a frame and the tooltip Rune shows, or -

The host loop below hit-tests the four elements, steps the Kern state on each
press and wheel step (a dismissal) and once a frame with what the pointer is
over, and must show the same tooltip as Rune on every frame.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

BAD = -4611686018427387904
DELAY = 500000
# A, B, C and F in 1/64 point: x0, y0, x1, y1.
RECTS = {1: (1280, 1280, 5120, 3200), 2: (5120, 1280, 8960, 3200),
         3: (12800, 1280, 16640, 3200), 4: (1280, 7680, 5120, 9600)}
COVERED = (14720, 1280, 16640, 3200)
NAMES = {1: "A", 2: "B", 3: "C", 4: "F"}
OPEN = 3
INVALID = [
    (5, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, DELAY, 0, 0), (0, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, DELAY, 0, 0),
    (0, 0, 1 << 51, 0, 0, 0, 1, 0, 0, 0, 0, DELAY, 0, 0), (0, 0, 0, -1, 0, 0, 1, 0, 0, 0, 0, DELAY, 0, 0),
    (0, 0, 0, 0, 1 << 41, 0, 1, 0, 0, 0, 0, DELAY, 0, 0), (0, 0, 0, 0, 0, 0, 7, 0, 0, 0, 0, DELAY, 0, 0),
    (0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0, DELAY, 0, 0), (0, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0, DELAY, 0, 0),
    (0, 0, 0, 0, 0, 0, 1, 0, 0, -(1 << 41), 0, DELAY, 0, 0), (0, 0, 0, 0, 0, 0, 1, 0, 0, 0, -(1 << 51), DELAY, 0, 0),
    (0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, (1 << 36) + 1, 0, 0), (0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, DELAY, -1, 0),
    (0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, DELAY, 0, 8), (0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, DELAY, 0, -1),
]


def scenes():
    out = []
    for line in (HERE / "reference.txt").read_text().splitlines():
        fields = line.split()
        if fields[0] == "scene":
            out.append([(int(fields[2]), int(fields[3]))])
        else:
            out[-1].append((fields[0], *fields[1:]))
    return out


def inside(rect, point):
    x0, y0, x1, y1 = rect
    return x0 <= point[0] < x1 and y0 <= point[1] < y1


def over(pos, forced, cover):
    """The host's hit test: (event, target, point)."""
    if forced:
        return 5, 4, (0, 0)
    if pos is None:
        return 0, 0, (0, 0)
    for target, rect in RECTS.items():
        if inside(rect, pos):
            if target == 3 and cover and inside(COVERED, pos):
                return 3, 3, (0, 0)
            return 2, target, pos
    return 1, 0, (0, 0)


def step(program, state, event, now, delay, skip):
    e, h, (px, py) = event
    args = (*state, e, h, px, py, now, delay, skip)
    kind = program.value(*args, 0)
    assert 0 <= kind <= 4, f"{program.arch} step {args}: {kind}"
    target = time = rest = 0
    point = (0, 0)
    if kind:
        time = program.value(*args, 2)
    if 2 <= kind <= 4:
        target = program.value(*args, 1)
    if kind == 2:
        rest = program.value(*args, 3)
        point = (program.value(*args, 4), program.value(*args, 5))
    return (kind, target, time, rest, *point)


def replay(program, scene):
    """Plays one scene and returns (frames, frames showing a tooltip)."""
    (skip, delay_c), *steps = scene
    state = (0, 0, 0, 0, 0, 0)
    pos, last, forced, cover = None, (22400, 9600), False, False
    frames = shown = 0
    for kind, *rest in steps:
        if kind == "m":
            pos = last = (int(rest[0]), int(rest[1]))
        elif kind == "l":
            pos = None
        elif kind == "o":
            forced = rest[0] == "1"
        elif kind == "v":
            cover = rest[0] == "1"
        elif kind == "d":
            delay_c = int(rest[0])
        elif kind in "pw":
            if kind == "p":
                pos = last
            state = step(program, state, (6, 0, (0, 0)), 0, DELAY, skip)
        else:
            now, want = int(rest[0]), rest[1]
            event = over(pos, forced, cover)
            delay = delay_c if event[1] == 3 else DELAY
            state = step(program, state, event, now, delay, skip)
            got = NAMES[state[1]] if state[0] == OPEN else "-"
            assert got == want, f"{program.arch} frame at {now}: {got}, Rune {want}, state {state}"
            frames += 1
            shown += got != "-"
    return frames, shown


def check_deadline(program):
    limit = 1 << 50
    # Move off an open tooltip, then onto another at the last valid tick.
    for now, skip in ((limit - 2, 1), (limit - 1, 1), (limit - 1, 2), (limit, 1 << 36)):
        warm = step(program, (OPEN, 1, now, 0, 0, 0), (1, 0, (0, 0)), now, DELAY, skip)
        assert warm == (1, 0, min(limit, now + skip), 0, 0, 0), (program.arch, warm)
        after = step(program, warm, (2, 2, (0, 0)), limit, DELAY, skip)
        assert after[0] == (OPEN if now + skip >= limit else 2), (program.arch, after)


def main():
    runs = programs(HERE / "help.kn")
    all_scenes = scenes()
    for program in runs:
        program.check("invalid", [(case, BAD) for case in INVALID])
        check_deadline(program)
        chosen = all_scenes if program.arch == "x86_64" else all_scenes[::8]
        with ThreadPoolExecutor(8) as pool:
            totals = list(pool.map(lambda s: replay(program, s), chosen))
        frames = sum(t[0] for t in totals)
        shown = sum(t[1] for t in totals)
        print(f"{program.arch} tooltips matched {frames} frames in {len(chosen)} scenes "
              f"({shown} showing a tooltip)")


if __name__ == "__main__":
    main()
