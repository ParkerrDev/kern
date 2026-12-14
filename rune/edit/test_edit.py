"""Check Rune's paired edits against the resulting text with marked carets."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

MAX = 2**63 - 1


def edits():
    # @ marks the primary, # a surviving secondary. Offsets are UTF-8 bytes.
    yield "aaaa bbbb", (0, 0), (0, 0), "X", (0, 0), 1, "X@aaaa bbbb"
    yield "aaaa bbbb", (0, 0), (5, 5), "X", (0, 0), 2, "X@aaaa X#bbbb"
    yield "aaaa bbbb", (1, 3), (2, 4), "Z", (1, 4), 1, "aZ@ bbbb"
    yield "aaaa bbbb", (3, 2), (1, 4), "Z", (4, 1), 1, "aZ@ bbbb"
    yield "aaaa bbbb", (0, 2), (2, 4), "é", (0, 2), 2, "é@é# bbbb"
    yield "aaaa bbbb", (4, 2), (0, 2), "", (4, 2), 2, "@ bbbb"
    yield "aaaa", (1, 1), (2, 0), "x", (0, 2), 1, "x@aa"
    yield "aaaa", (2, 2), (4, 2), "x", (2, 4), 1, "aax@"
    yield "aaaa", (2, 0), (2, 2), "x", (2, 0), 1, "x@aa"
    yield "h", (0, 0), (5, 5), "x", (0, 0), 2, "x@hx#"
    yield "h", (7, 5), (0, 1), "é", (0, 1), 1, "é@"
    yield "foo bar foo", (11, 8), (0, 3), "🙂", (11, 8), 2, "🙂# bar 🙂@"
    yield "a🙂bcé!", (6, 9), (5, 1), "", (6, 9), 2, "a#b@!"
    yield "alpha\nbeta", (8, 8), (2, 2), "XY", (8, 8), 2, "alXY#pha\nbeXY@ta"


def expected(marked):
    text = bytearray()
    carets = {}
    for ch in marked:
        if ch in "@#":
            carets[ch] = len(text)
        else:
            text.extend(ch.encode())
    return len(text), carets["@"], carets.get("#", carets["@"]), len(carets)


def pair_cases():
    for old, primary, secondary, insert, normalized, count, marked in edits():
        args = (len(old.encode()), *primary, *secondary, len(insert.encode()))
        for k, value in enumerate((count, *normalized, *expected(marked))):
            yield (*args, k), value
    for k in range(7):
        yield (MAX, 0, 0, MAX, MAX, 1, k), -1
        yield (0, 0, 0, 0, 0, MAX, k), (1, 0, 0, MAX, MAX, MAX, 1)[k]
        yield (MAX, 0, MAX, MAX, 0, MAX, k), (1, 0, MAX, MAX, MAX, MAX, 1)[k]
        half = MAX // 2
        yield (3, 0, 1, 2, 3, half, k), (2, 0, 1, MAX, half, MAX, 2)[k]
        yield (3, 0, 1, 2, 3, half+1, k), -1
        args = [4, 0, 2, 2, 4, 0, 0]
        args[k] = -(2**63)
        yield tuple(args), -1
    yield (4, 0, 2, 2, 4, 0, 7), -1


def snap_cases():
    # One atomic replacement over model bytes 1..5 in the literal a\x00b.
    for at, landing in enumerate((0, 1, 1, 5, 5, 5, 6)):
        yield (6, 1, 5, at, at), landing
    for a, b, start, stop in ((2, 3, 1, 5), (0, 2, 0, 5), (4, 8, 1, 6), (5, 6, 5, 6)):
        yield (6, 1, 5, a, b), start
        yield (6, 1, 5, b, a), stop
    yield (MAX, 1, MAX, MAX//2+1, MAX//2+1), MAX
    yield (MAX, 0, MAX, MAX//2, MAX//2), 0
    yield (6, 2, 2, 2, 2), 2
    for args in ((6, 2, 1, 0, 0), (6, 1, 7, 4, 4), (6, 1, 5, -1, 3), (6, 1, 5, 3, -1)):
        yield args, -1


def test_edit():
    pairs = list(pair_cases())
    for program in programs(HERE / "pair.kn"):
        program.check("edit_pair", pairs)
        print(f"{program.arch} passed {len(pairs)} paired edit checks")
    snaps = list(snap_cases())
    body = (HERE / "snap.kn").read_bytes() + b"\nfn main(n,l,r,p,q) = edit_snap(n,l,r,p,q)\n"
    for program in programs(HERE.parent / "text/offsets.kn", laws=HERE / "snap.laws.kn", main=body):
        program.check("edit_snap", snaps)
        print(f"{program.arch} passed {len(snaps)} selection boundary checks")


if __name__ == "__main__":
    test_edit()
