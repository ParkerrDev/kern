"""Replay upstream Rune's text field keys through the Kern field kernels.

reference.txt holds rune-edit's own answers at the pinned revision: word
stops, Backspace starts, the Extended_Pictographic table and 5,698
distinct outcomes of 93,600 keys on five fields. The test plays a host:
it reads the field's grapheme boundaries and word runs from the reference,
asks Kern what each key does, applies the result and compares the field.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

MAINS = {
    "key": ("key", "fn main(k,c,m,p,f) = field_key(k,c,m,p,f)"),
    "move": ("move", "fn main(n,a,f,m,e,t,k) = field_move(n,a,f,m,e,t,k)"),
    "edit": ("move", "fn main(n,a,f,x,t,l,k) = field_edit(n,a,f,x,t,l,k)"),
    "word": ("word", "fn main(o,a,b,c,d,e,f,g,h,i,k) = if o == 0 { field_word_back(a,b,c,d,e,f,g,k) } "
                     "else { field_word_next(a,b,c,d,e,f,g,h,i,k) }"),
    "cluster": ("cluster", "fn main(o,a,b,c) = if o == 0 { field_pictographic(a) } else { "
                           "if o == 1 { field_cluster(a,b) } else { field_backspace(a,b,c) } }"),
}


class Kernel:
    """One built library. Results are cached by arguments."""

    def __init__(self, program):
        self.program = program
        self.seen = {}

    def __call__(self, *args):
        if args not in self.seen:
            self.seen[args] = self.program.value(*args)
        return self.seen[args]


class Field:
    def __init__(self, data):
        self.s = bytes(data["text"])
        self.prev = data["prev"]
        self.next = data["next"]
        self.runs = data["runs"]

    def line_start(self, i):
        return self.s.rfind(b"\n", 0, i) + 1

    def line_end(self, i):
        j = self.s.find(b"\n", i)
        return len(self.s) if j < 0 else j

    def run_before(self, j):
        if j == 0:
            return None
        if self.s[j - 1] == 10:
            return self.prev[j], 3
        return next(((a, c) for a, z, c in self.runs if a < j <= z), None)

    def run_after(self, j):
        if j >= len(self.s):
            return None
        if self.s[j] == 10:
            return self.next[j], 3
        return next(((z, c) for a, z, c in self.runs if a <= j < z), None)


def word_back(k, f, pills, i):
    j = i
    for _ in range(64):
        pill = next((a for a, b in pills if a < j <= b), -1)
        run = f.run_before(j)
        start, kind = run if run else (-1, -1)
        newline = int(start > 0 and f.s[start - 1] == 10)
        covered = int(any(a < start <= b for a, b in pills))
        last = max((b for _, b in pills if start < b < j), default=-1) if run else -1
        args = (0, j, pill, start, kind, newline, covered, last, 0, 0)
        if k(*args, 0) == 1:
            return k(*args, 1)
        j = k(*args, 1)
    raise AssertionError("word back did not finish")


def word_next(k, f, pills, i, mac):
    j, phase, n = i, 0, len(f.s)
    for _ in range(64):
        pill = next((b for a, b in pills if a <= j < b), -1)
        run = f.run_after(j)
        stop, kind = run if run else (-1, -1)
        clip = min((a for a, _ in pills if j < a < stop), default=-1)
        later = f.run_after(stop) if run else None
        ahead = 4 if run and any(a <= stop < b for a, b in pills) else (later[1] if later else -1)
        args = (1, mac, phase, n, j, pill, stop, kind, clip, ahead)
        phase, j = k(*args, 0), k(*args, 1)
        if phase == 2:
            return j
    raise AssertionError("word next did not finish")


def backspace(k, f, i):
    start = f.prev[i]
    chars = f.s[start:i].decode()
    state = 0
    for ch in chars:
        state = k(1, state, ord(ch), 0)
    return k(2, state, start, i - len(chars[-1].encode()))


def load():
    fields, pills, words, backs, keys, pict = {}, {}, [], [], [], []
    for line in (HERE / "reference.txt").read_text().splitlines():
        tag, *rest = line.split()
        v = list(map(int, rest))
        if tag == "pict":
            pict.append(v)
        elif tag == "text":
            fields[v[0]] = {"text": v[1:], "prev": {}, "next": {}, "runs": []}
        elif tag == "grapheme":
            fields[v[0]]["prev"][v[1]], fields[v[0]]["next"][v[1]] = v[2], v[3]
        elif tag == "backspace":
            backs.append(v)
        elif tag == "run":
            fields[v[0]]["runs"].append(tuple(v[1:]))
        elif tag == "pill":
            pills.setdefault((v[0], v[1]), []).append((v[2], v[3]))
        elif tag == "word":
            words.append(v)
        elif tag == "key":
            keys.append(v)
    return {t: Field(d) for t, d in fields.items()}, pills, words, backs, keys, pict


def outcome(old, new, anchor, focus, copy, blur):
    prefix = next((i for i, (x, y) in enumerate(zip(old, new)) if x != y), min(len(old), len(new)))
    tail = min(len(old), len(new)) - prefix
    suffix = next((i for i, (x, y) in enumerate(zip(old[::-1][:tail], new[::-1][:tail])) if x != y), tail)
    return (anchor, focus, prefix, len(old) - prefix - suffix, len(new) - prefix - suffix, copy, blur, 0)


def play(k, f, platform, anchor, focus, code, ch, bits):
    act, mot, ext = (lambda p: (p // 1000, p // 10 % 100, p % 10))(k["key"](code, ch, bits, platform, 3))
    s, n = f.s, len(f.s)
    lo, hi = min(anchor, focus), max(anchor, focus)
    new, copy, blur = s, -1, 0
    if act == 1:
        target = {0: lambda: f.prev[focus], 1: lambda: f.next[focus],
                  2: lambda: word_back(k["word"], f, [], focus),
                  3: lambda: word_next(k["word"], f, [], focus, int(platform == 1)),
                  4: lambda: f.line_start(focus), 6: lambda: f.line_start(focus),
                  5: lambda: f.line_end(focus), 7: lambda: f.line_end(focus)}.get(mot, lambda: -1)()
        anchor, focus = (k["move"](n, anchor, focus, mot, ext, target, i) for i in (0, 1))
    elif act in (2, 3, 4, 9, 11):
        target = 0
        if act == 2 and lo == hi and lo > 0:
            target = (backspace(k["cluster"], f, lo), word_back(k["word"], f, [], lo), f.line_start(lo))[mot]
        elif act == 3 and lo == hi and lo < n:
            target = f.next[lo] if mot == 0 else word_next(k["word"], f, [], lo, int(platform == 1))
        elif act == 4 and lo == hi:
            target = f.line_end(focus)
        elif act == 11:
            target = 1
        newline = int(lo < n and s[lo] == 10)
        start, removed, typed, caret = (k["edit"](n, anchor, focus, act, target, newline, i) for i in range(4))
        new = s[:start] + (bytes([ch]) if act == 11 else b"") + s[start + removed:]
        if removed or typed:
            anchor = focus = caret
        if act == 9:
            copy = hi - lo
    elif act == 5:
        anchor, focus = 0, n
    elif act == 8:
        copy = hi - lo
    elif act == 10:
        blur = 1
    return outcome(s, new, anchor, focus, copy, blur)


def replay(k, data):
    fields, pills, words, backs, keys, pict = data
    for lo, hi in pict:
        got = [k["cluster"](0, c, 0, 0) for c in (lo - 1, lo, hi, hi + 1)]
        assert got == [0, 1, 1, 0], (lo, hi, got)
    for t, i, expected in backs:
        if i > 0:
            assert backspace(k["cluster"], fields[t], i) == expected, (t, i)
    for t, p, i, back, *ahead in words:
        set_ = pills.get((t, p), [])
        assert word_back(k["word"], fields[t], set_, i) == back, ("back", t, p, i)
        for platform, expected in enumerate(ahead):
            got = word_next(k["word"], fields[t], set_, i, int(platform == 1))
            assert got == expected, ("next", t, p, i, platform, got, expected)
    count = 0
    for t, platform, anchor, focus, code, ch, mask, *expected in keys:
        for bits in range(32):
            if mask >> bits & 1:
                got = play(k, fields[t], platform, anchor, focus, code, ch, bits)
                assert got == tuple(expected), (t, platform, anchor, focus, code, ch, bits, got, expected)
                count += 1
    return len(pict), sum(1 for b in backs if b[1] > 0), len(words), count


def test_field():
    data = load()
    builds = {}
    for name, (library, main) in MAINS.items():
        builds[name] = programs(HERE / f"{library}.kn", laws=HERE / f"{name}.laws.kn",
                                main=b"\n" + main.encode() + b"\n", build_timeout=900)
    native = {name: Kernel(next(g)) for name, g in builds.items()}
    pict, backs, words, keys = replay(native, data)
    calls = sum(len(k.seen) for k in native.values())
    print(f"x86_64 replayed {keys} keys, {words} word starts, {backs} Backspace starts and "
          f"{pict} pictographic ranges in {calls} distinct calls")
    arm = {name: next(g) for name, g in builds.items()}
    sampled = 0
    for name, kernel in native.items():
        for n, (args, value) in enumerate(sorted(kernel.seen.items())):
            if n % 16 == 0:
                assert arm[name].value(*args) == value, (name, args)
                sampled += 1
    for g in builds.values():
        for _ in g:
            pass
    print(f"aarch64 matched {sampled} sampled calls")


if __name__ == "__main__":
    test_field()
