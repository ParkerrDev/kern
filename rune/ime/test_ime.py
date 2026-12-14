"""Replay Rune composition events and UTF-8 preedit ranges on both targets."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import ROOT, programs

MAX = 2**63 - 1
MIN = -(2**63)
ENTRIES = {
    "step": ("o,e,n,s,k", "e==1 && k==1 && s==1", 1),
    "floor": ("n,p,x,y,z", "x==191 && p>0", "p"),
    "take": ("n,i,p,t,a,b,x,y", "p>0 && b>n", "p"),
    "clause": ("n,a,b,i,k", "a==b && i==0 && k==2", 1),
}


def builds(name):
    args, condition, wrong = ENTRIES[name]
    library = HERE / ("step.kn" if name == "step" else "cursor.kn")
    laws = HERE / f"{name}.laws.kn"
    header = f"\nfn main({args}) = "
    body = f"ime_{name}({args})"
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "wrong.kn"
        path.write_text(library.read_text() + header + f"if {condition} {{{wrong}}} else {{{body}}}")
        result = subprocess.run([ROOT / "kern-cross", "check", path, "--strict", "--laws", laws],
                                check=False, timeout=20, capture_output=True)
        if result.returncode != 1 or b"E34" not in result.stderr:
            raise AssertionError((name, result.returncode, result.stderr))
    return programs(library, laws=laws, main=(header + body + "\n").encode())


def transitions():
    for before, event, incoming, after, effect, wipe in (
        ("", 0, "に", "に", 0, 0),
        ("に", 0, "日本", "日本", 0, 1),
        ("日本", 1, "日本", "", 1, 1),
        ("x", 6, "", "", 0, 1),
        ("かん", 1, "漢", "", 1, 1),
        ("", 1, "🙂", "", 1, 0),
        ("x", 1, "", "", 1, 1),
        ("あ", 0, "", "", 0, 1),
        ("", 2, "", "", 3, 0),
        ("字", 2, "", "字", 0, 0),
        ("字", 3, "", "字", 0, 0),
        ("字", 4, "", "字", 0, 0),
        ("🦀x", 5, "", "", 2, 0),
        ("", 5, "", "", 0, 0),
    ):
        for k, value in enumerate((len(after.encode()), effect, wipe)):
            yield (len(before.encode()), event, len(incoming.encode()), 0, k), value
    for old, event, text in (("", 0, "かな"), ("", 1, "仮名"), ("字", 5, ""), ("", 2, "")):
        for k, value in enumerate((0, 0, int(bool(old)))):
            yield (len(old.encode()), event, len(text.encode()), 1, k), value
    yield (MAX, 0, MAX, 0, 0), MAX
    yield (0, 1, 0, 2, 1), -1
    for args in ((-1, 1, 2, 2), (0, MIN, 0, 1), (1, 7, 0, 2), (1, 1, -1, 2),
                 (1, 5, 1, 0), (2, 0, 0, MAX)):
        yield (*args[:3], 0, args[3]), -1


def window(data, pos):
    if not 0 <= pos < len(data):
        return -1, -1, -1
    return tuple(data[i] if i >= 0 else -1 for i in range(pos, pos - 3, -1))


def offsets():
    for text in ("", "日本語", "😀aé日\r\n", "a\u0301🌍", "\0\u07ff\uffff\U0010ffff"):
        data = text.encode()
        for pos in (*range(len(data) + 1), MAX):
            expected = len(data[:pos].decode(errors="ignore").encode())
            yield (len(data), pos, *window(data, pos)), expected
    yield (MAX, MAX - 1, 191, 191, 191), MAX - 4
    for args in ((1, MIN, -1, -1, -1), (1, 0, 128, -1, -1), (0, 0, 1, 1, 1),
                 (10, 5, 256, 0, 0), (1, 0, 0, 0, 0), (5, 1, 5, -1, -1)):
        yield args, -1


def check_commit(step):
    text = "hé🙂".encode()
    marked = b""
    for event, payload in ((0, "に"), (0, "日本"), (1, "日本"), (0, "x"), (6, "")):
        incoming = payload.encode()
        args = len(marked), event, len(incoming), 0
        length, effect = (step.value(*args, k) for k in (0, 1))
        if effect == 1:
            text = text[:1] + incoming + text[3:]
        marked = incoming if length else b""
        if len(marked) != length:
            raise AssertionError((step.arch, args, length))
    if text.decode() != "h日本🙂" or marked:
        raise AssertionError((step.arch, text, marked))


def check_cursor(floor, take, clause):
    data = "日本語".encode()
    n = len(data)
    plain = [(0, 9, 0)]
    first = [(0, 3, 1), (3, 9, 0)]
    middle = [(0, 3, 0), (3, 6, 1), (6, 9, 0)]
    for cursor, expected, spans in (
        ((1, 4), (0, 3), first), ((5, 1), (0, 3), first), ((1, 2), (0, 0), plain),
        ((50, 99), (9, 9), plain), ((6, 3), (3, 6), middle),
        ((8, MAX), (6, 9), [(0, 6, 0), (6, 9, 1)]),
        ((9, 0), (0, 9), [(0, 9, 1)]), (None, (-1, -1), plain),
    ):
        pair = [floor.value(n, p, *window(data, p)) for p in cursor] if cursor else [-1, -1]
        if tuple(sorted(pair)) != expected:
            raise AssertionError((floor.arch, cursor, pair))
        for i in range(3):
            values = spans[i] if i < len(spans) else (-1, -1, -1)
            clause.check("ime_clause", [((n, *pair, i, k), v) for k, v in enumerate(values)])

    for ranges, expected in (
        ([(1, 4, 1)], -1), ([(0, 3, 1), (3, 4, 0), (6, 9, 1)], -1),
        ([(0, 3, 0), (3, 6, 1), (6, 9, 1)], 2), ([(0, 9, 0)], 0),
        ([(3, 3, 1)], -1), ([(6, 3, 0)], -1), ([(0, MAX, 1)], -1),
    ):
        chosen = 0
        for i, (a, b, target) in enumerate(ranges, 1):
            chosen = take.value(n, i, chosen, target, a, b, window(data, a)[0], window(data, b)[0])
        if chosen != expected:
            raise AssertionError((take.arch, ranges, chosen))
    clause.check("ime_clause", [((0, 0, 0, 0, 0), -1), ((n, -1, 3, 0, 0), -1),
                                ((MAX, MAX, 0, 0, 1), MAX), ((n, 0, n, 0, 3), -1)])


def test_ime():
    for step, floor, take, clause in zip(*(builds(name) for name in ENTRIES), strict=True):
        step.check("ime_step", transitions())
        check_commit(step)
        floor.check("ime_floor", offsets())
        check_cursor(floor, take, clause)
        print(f"{step.arch} passed composition transitions, UTF-8 cursor and clause checks")


if __name__ == "__main__":
    test_ime()
