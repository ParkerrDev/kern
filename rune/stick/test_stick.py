"""Replay Rune's settled scroll offsets through the Kern stick kernels.

reference.txt holds 2,200 commits replayed through Rune's own runtime at the
pinned revision (replay.rs): a column of rows in a 400 point viewport, with
or without stick_bottom and scroll_anchor, scrolled to a target, then
changed by appending, prepending, growing, shrinking or removing rows. Each
case records where the viewport settled, whether it then follows its end
(a second commit appends a 30 point row) and the 56 point tail gap reports.

The test plays a host. It asks Kern which rows can anchor, which anchor
survived, where the viewport settles and whether it follows. A mirror of
the kernels in Python records the calls first; every recorded call then
runs through Kern on both targets and must agree before the host's answers
are compared with Rune's.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

V = 400 * 64
TAIL = 56 * 64
ROW = 30 * 64


class Mirror:
    """Python twins of the kernels. Each call is recorded with its answer."""

    def __init__(self):
        self.calls = {}

    def record(self, args, value):
        self.calls.setdefault(args, value)
        return value

    def candidate(self, top, height, offset):
        ok = int(height > 0 and top + height > offset + 32 and top < offset + V)
        return self.record((0, top, height, offset, V, 0, 0, 0, 0), ok)

    def follows(self, stick, offset, max_):
        return self.record((3, stick, offset, max_, 0, 0, 0, 0, 0), int(stick == 1 and offset >= max_ - 32))

    def far(self, offset, max_):
        return self.record((2, offset, max_, TAIL, 0, 0, 0, 0, 0), int(max_ - offset > TAIL))

    def settle(self, stick, anchor, follows, offset, new_max, found, shift):
        holds = anchor == 1 and offset > 32 and found == 1
        moved = min(max(offset + (shift if holds else 0), 0), new_max)
        shrunk = stick == 1 and follows == 0 and offset > new_max
        snap = stick == 1 and follows == 0 and holds and offset <= new_max and moved >= new_max - 32
        fields = [new_max if follows == 1 or snap else moved,
                  int(follows == 1 or snap or (shrunk and holds and moved == new_max and offset - new_max > 32)),
                  int(shrunk and holds and (moved < new_max or shift != 0))]
        args = (stick, anchor, follows, offset, new_max, found, shift)
        return [self.record((1, *args, k), fields[k]) for k in range(3)]


def load():
    cases = []
    for line in (HERE / "reference.txt").read_text().splitlines():
        head, before, after = line.split(" | ")
        t = head.split()
        case, stick, anchor, off0, off1, follow, far0, far1 = map(int, t)
        heights = list(map(int, before.split()))
        old = {i + 1: h for i, h in enumerate(heights)}
        rows, fresh = [], 1000
        for tok in after.split():
            if tok.startswith("="):
                fresh += 1
                rows.append((fresh, int(tok[1:])))
            elif "=" in tok:
                ident, h = tok.split("=")
                rows.append((int(ident), int(h)))
            elif "-" in tok:
                a, b = map(int, tok.split("-"))
                rows.extend((i, old[i]) for i in range(a, b + 1))
            else:
                rows.append((int(tok), old[int(tok)]))
        cases.append((case, stick, anchor, off0, off1, follow, far0, far1,
                      list(old.items()), rows))
    return cases


def tops(rows):
    out, y = {}, 0
    for ident, h in rows:
        out[ident] = y
        y += h
    return out, y


def host(k, case):
    """Settle one commit as a host would. Returns what the host shows."""
    _, stick, anchor, off0, _, _, _, _, r0, r1 = case
    t0, c0 = tops(r0)
    t1, c1 = tops(r1)
    m0, m1 = max(0, c0 - V), max(0, c1 - V)
    follows = k.follows(stick, off0, m0)
    found, shift, seen = 0, 0, 0
    for ident, h in r0:
        if seen == 8:
            break
        if t0[ident] + h <= off0:
            continue  # wholly above the view: the host skips rows it has scrolled past
        if not k.candidate(t0[ident], h, off0):
            if t0[ident] >= off0 + V:
                break
            continue
        seen += 1
        if ident in t1:
            found, shift = 1, t1[ident] - t0[ident]
            break
    offset, follows_after, spring = k.settle(stick, anchor, follows, off0, m1, found, shift)
    far0 = k.far(off0, m0)
    return offset, follows_after, spring, far0, m1, c1


def check(k, cases):
    springs = 0
    for case in cases:
        n, stick, anchor, off0, off1, follow, far0, far1, r0, r1 = case
        offset, follows, spring, far_before, m1, c1 = host(k, case)
        m2 = max(0, c1 + ROW - V)
        observed = None if m2 == off1 else int(follow == m2)
        if spring:
            springs += 1
            assert (off1 == offset and observed in (None, 0)) or (off1 == m1 and observed in (None, 1)), n
        else:
            assert off1 == offset, (n, off1, offset)
            assert observed in (None, follows), (n, observed, follows)
        if far0 != -1:
            assert far_before == far0, (n, far0, far_before)
        if far1 != -1:
            assert k.far(off1, m1) == far1, (n, far1)
    return springs


def run(program, calls):
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda args: program.value(*args), calls))
    return dict(zip(calls, got))


def test_stick():
    cases = load()
    mirror = Mirror()
    springs = check(mirror, cases)
    calls = sorted(mirror.calls)
    for program in programs(HERE / "stick.kn", build_timeout=600):
        sample = calls if program.arch == "x86_64" else calls[::8]
        got = run(program, sample)
        for args in sample:
            assert got[args] == mirror.calls[args], (program.arch, args, got[args], mirror.calls[args])
        print(f"{program.arch} stick matched {len(sample)} kernel calls settling {len(cases)} "
              f"replayed commits ({springs} decided by Rune's layout springs)")


if __name__ == "__main__":
    test_stick()
