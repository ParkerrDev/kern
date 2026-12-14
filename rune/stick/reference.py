"""Compact the scroll replay into reference.txt.

Run the replay (replay.rs, built as an example of Rune's rune crate) and
pipe its output through this module. Lengths become whole 1/64 points.
Each line keeps the case number, stick, anchor, the offset before, after
the change and after a 30 point row is appended, and both tail gap
reports, then the rows before the change as heights (their ids are 1, 2,
3 and so on), then the rows after it. A row after the change is `id` when
it kept its height, `id=h` when its height changed and `=h` when it is
new; `a-b` stands for rows a through b unchanged.
"""

import sys
from fractions import Fraction


def units(text):
    v = Fraction(text) * 64
    assert v.denominator == 1, text
    return int(v)


def compact(line):
    t = line.split()
    case, stick, anchor = t[0], t[1], t[2]
    before, after, far0, far1 = t[4], t[5], t[6], t[7]
    i = 8
    n0 = int(t[i]); i += 1
    r0 = [(int(t[i + 2 * k]), units(t[i + 2 * k + 1])) for k in range(n0)]; i += 2 * n0
    n1 = int(t[i]); i += 1
    r1 = [(int(t[i + 2 * k]), units(t[i + 2 * k + 1])) for k in range(n1)]; i += 2 * n1
    follow = t[i]
    assert [r[0] for r in r0] == list(range(1, n0 + 1))
    old = dict(r0)
    out = []
    for ident, h in r1:
        if ident in old and old[ident] == h:
            if out and isinstance(out[-1], list) and out[-1][1] == ident - 1:
                out[-1][1] = ident
            else:
                out.append([ident, ident])
        elif ident in old:
            out.append(f"{ident}={h}")
        else:
            out.append(f"={h}")
    after_rows = " ".join(
        (f"{x[0]}" if x[0] == x[1] else f"{x[0]}-{x[1]}") if isinstance(x, list) else x for x in out)
    heights = " ".join(str(h) for _, h in r0)
    nums = " ".join(str(units(v)) for v in (before, after, follow))
    return f"{case} {stick} {anchor} {nums} {far0} {far1} | {heights} | {after_rows}"


if __name__ == "__main__":
    for line in sys.stdin:
        print(compact(line))
