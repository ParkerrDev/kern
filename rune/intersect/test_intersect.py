"""Replay upstream Rune's intersection reports through the Kern kernel.

reference.txt comes from replay.rs at the pinned revision, in 1/64 point:

  scene n top right bottom left boxed
                     a new runtime, the root margin, and 1 when the elements sit in a
                     280 by 200 point clipping box at (60, 40)
  item id x y w h clear
                     an element's place within its parent; clear is 1 when transparent
  step               the frames after the elements moved
  e id hit ratio ix iy iw ih tx ty tw th rx ry rw rh
                     a report, with the ratio's f32 bits

The host loop below asks Kern for each element's report and bucket (how many of
the thresholds 0, 0.25, 0.5, 0.75 and 1 it meets) after every step. An element
must report exactly when its bucket changes, with the same hit, intersection,
target and root rects as Rune and a ratio that rounds to Rune's f32.
"""

import struct
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

BAD = -4611686018427387904
VIEW = (0, 0, 25600, 19200)
BOX = (3840, 2560, 3840 + 17920, 2560 + 12800)
THRESHOLDS = (0, 16384, 32768, 49152, 65536)
BIG = 1 << 30
ZERO = [0] * 20
def invalid(at, value):
    """A request with argument `at` (1 to 18 the report's, 19 the field) set to `value`."""
    case = [0] * 20
    case[at] = value
    return case


INVALID = [invalid(1, BIG + 1), invalid(4, -BIG - 1), invalid(8, BIG + 1), invalid(9, -BIG - 1),
           invalid(13, 2), invalid(13, -1), invalid(16, BIG + 1), invalid(18, 2), invalid(18, -1),
           invalid(19, 11), invalid(19, -1)]


def f32_bits(value):
    return struct.unpack("<I", struct.pack("<f", value))[0]


def scenes():
    out = []
    for line in (HERE / "reference.txt").read_text().splitlines():
        fields = line.split()
        if fields[0] == "scene":
            out.append({"margin": tuple(map(int, fields[2:6])), "boxed": fields[6] == "1",
                        "steps": [], "items": []})
        elif fields[0] == "item":
            out[-1]["items"].append(tuple(map(int, fields[1:])))
        elif fields[0] == "step":
            out[-1]["steps"].append((out[-1]["items"], []))
            out[-1]["items"] = []
        else:
            out[-1]["steps"][-1][1].append(tuple(map(int, fields[1:])))
    return out


def replay(program, scene):
    """Plays one scene and returns (element steps, reports, partial ratios)."""
    margin, boxed = scene["margin"], scene["boxed"]
    clip = (1, *BOX) if boxed else (0, 0, 0, 0, 0)
    buckets = {}
    count = reports = partial = 0
    for items, seen in scene["steps"]:
        got = {e[0]: e for e in seen}
        assert len(got) == len(seen), f"two reports for one element in {seen}"
        for iid, x, y, w, h, clear in items:
            target = (x + BOX[0], y + BOX[1], w, h) if boxed else (x, y, w, h)
            args = (0, *target, *VIEW, *margin, *clip, 1 - clear)
            hit = program.value(*args, 0)
            num, den = (program.value(*args, 5), program.value(*args, 6)) if hit else (0, 1)
            bucket = 0
            for t in THRESHOLDS:
                if program.value(1, hit, num, den, t, *ZERO[:15]) != 1:
                    break
                bucket += 1
            count += 1
            if bucket == buckets.get(iid, 0):
                assert iid not in got, f"{program.arch} {iid} reported {got[iid]} in bucket {bucket}"
                continue
            buckets[iid] = bucket
            assert iid in got, f"{program.arch} {iid} moved to bucket {bucket} with no report"
            fields = [program.value(*args, f) for f in (1, 2, 3, 4, 7, 8, 9, 10)]
            want = (iid, hit, f32_bits(num / den), *fields[:4], *target, *fields[4:])
            assert got[iid] == want, f"{program.arch} {got[iid]} != {want}"
            reports += 1
            partial += hit and num != den
    return count, reports, partial


def main():
    runs = programs(HERE / "intersect.kn")
    all_scenes = scenes()
    for program in runs:
        program.check("invalid", [(case, BAD) for case in INVALID])
        chosen = all_scenes if program.arch == "x86_64" else all_scenes[::8]
        with ThreadPoolExecutor(8) as pool:
            totals = list(pool.map(lambda s: replay(program, s), chosen))
        count = sum(t[0] for t in totals)
        reports = sum(t[1] for t in totals)
        partial = sum(t[2] for t in totals)
        print(f"{program.arch} intersections matched {reports} reports over {count} element steps "
              f"in {len(chosen)} scenes ({partial} partial ratios)")


if __name__ == "__main__":
    main()
