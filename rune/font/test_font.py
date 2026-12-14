"""Bounded parsing, strict helper laws and differential shaping on both targets."""
import os
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.font.fixture import HERE, ROOT, bank, build, inter, reference, request, responses, value
from rune.font.synthetic import kern, layout, ligature, sfnt, tables, words
from rune.font.wrap import breaks, build_greedy
from rune.harness import TARGETS, programs


def check_shapes(command):
    base = sfnt(tables())
    faces = [base, sfnt(tables(500, wide=True)), sfnt(tables(600) | {"GPOS": kern(-100)}),
             sfnt(tables(700) | {"GSUB": ligature(1)})]
    data = bank(faces) + b"".join(request("AB A\n", 10, w, count=4)
                                  for w in (400, 450, 600, 800))
    rows = list(responses(command, data + request("") + request("B"*4096, 10)))
    assert len(rows) == 6
    for i, (metrics, clusters) in enumerate(rows[:4]):
        assert metrics[:5] == [i, 1000, 800, -200, 60]
        assert value(metrics[5]) == [21, 21, 20, 12][i]
        assert [c[2] for c in clusters] == ([1, 1, 2, 0] if i == 3 else [2, 3, 1, 2, 0])
        assert [c[1] for c in clusters] == ([2, 3, 4, 5] if i == 3 else [1, 2, 3, 4, 5])
        assert [c[5:] for c in clusters[-3:]] == [(1, 0), (0, 1), (2, 0)]
    assert rows[4][1] == [] and rows[4][0][-1] == 0
    assert len(rows[5][1]) == 4096 and value(rows[5][0][-1]) == 4096*6
    last, = responses(command, bank([base]*8) + request("B", first=7))
    assert last[0][0] == 7


def rejects(command):
    face = sfnt(tables())
    start = bank([face])
    valid = request("AB")
    bad = [(b"", b"short"), (bank([]), b"count"), (bank([face]*9), b"count"),
           (pack("<ii", 1, 8388609), b"size"), (start[:-1], b"short"),
           (start+valid[:8], b"short"), (start+valid[:-1], b"short")]
    for arg in (dict(first=-1), dict(count=2), dict(weight=0), dict(weight=1001),
                dict(pixels=0), dict(pixels=float("nan")), dict(pixels=1025), dict(mono=2)):
        bad.append((start+request("A", **arg), b"invalid"))
    for text, reason in [(b"\xc0\x80", b"utf8"), ("X", b"missing"), ("A"*4097, b"length"),
                         ("a", b"missing"), ("A\u0301", b"unsupported"), ("\t", b"unsupported"),
                         ("\u05d0", b"unsupported"), ("\U0001f600", b"unsupported")]:
        bad.append((start+request(text), reason))
    for changes, reason in [
        ({"hmtx": bytes(12)}, b"range"), ({"OS/2": bytes(6)}, b"weight"),
        ({"head": bytes(20)}, b"head"), ({"maxp": bytes(6)}, b"metrics"),
        ({"fvar": bytes(4)}, b"variable"), ({"kern": bytes(4)}, b"legacy"),
        ({"cmap": tables()["cmap"][:-1]}, b"range"),
        ({"cmap": tables(wide=True)["cmap"][:-4]+bytes([255])*4}, b"group"),
        ({"cmap": tables()["cmap"][:-2]+words(10)}, b"glyph"),
        ({"GPOS": kern(-700)}, b"advance"), ({"GPOS": kern(-1)[:-3]}, b"range"),
        ({"GSUB": ligature(9)}, b"substitution"),
        ({"GSUB": layout(b"liga", 7, words(1))}, b"unsupported"),
        ({"GSUB": layout(b"calt", 6, words(2))}, b"context"),
    ]:
        bad.append((bank([sfnt(tables() | changes)])+valid, reason))
    for raw, reason in bad:
        result = run(command, input=raw, capture_output=True, timeout=5)
        if result.returncode != 2 or result.stdout or reason not in result.stderr:
            raise AssertionError((reason, result.stderr, result.stdout[:32]))
    return len(bad)


def integration(command, greedy, fonts):
    texts = ["a red kite", "a   red  kite ", "unbreakable", "aa abcdefghijkl zz",
             "line\nnext word\n", "\n\nx", " word  ", "a b c d", "ink dry pen",
             "W", "abc\n\ndef", None, "a red\u00a0kite", ""]
    data = bank(fonts) + b"".join(request(t, 16) for t in texts if t is not None)
    runs = iter(responses(command, data))
    cases, expected = [], []
    for line in (HERE.parent / "greedy/reference.kn").read_text().splitlines():
        _, name, _, *fields, _ = line.split()
        if name.startswith("atoms"):
            text = texts[int(name[5:])-1]
            if text is not None:
                _, clusters = next(runs)
                actual = [len(clusters)]
                for _, end, _, _, advance, kind, _ in clusters:
                    assert advance % 16 == 0
                    actual.extend((end, advance//16, kind))
                assert actual == list(map(int, fields)), (name, actual)
        elif text is not None:
            _, anywhere, width = name.split("_")
            cases.append((clusters, int(width), int(anywhere)))
            expected.append(list(map(int, fields)) if text else [0])
    assert next(runs, None) is None and len(expected) == 286
    assert list(breaks(greedy, cases)) == expected


def main():
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    for program in programs(HERE / "rules.kn"):
        program.check("font", [((0, 0, 8, 7, 2), 0), ((1, 3, 4, 2, 0), 1),
                               ((2, 450, 500, 0, 0), 50), ((2, 300, 200, 0, 0), 100)])
    checkout = Path(os.environ.get("RUNE_ROOT", ROOT / ".research/rune"))
    fonts = inter(checkout) if "RUNE_ROOT" in os.environ or checkout.is_dir() else None
    if not fonts:
        print("Set RUNE_ROOT to replay the Inter and greedy references")
    with TemporaryDirectory() as folder:
        for arch, runner in TARGETS:
            command = [*runner, build(folder, arch)]
            check_shapes(command)
            count = rejects(command)
            print(arch, "7 synthetic runs,", count, "rejections")
            if fonts:
                assert reference(command, fonts) == 32
                integration(command, [*runner, build_greedy(folder, arch)], fonts)
                print(arch, "32 Rune runs, 286 wrapped paragraphs")


if __name__ == "__main__":
    main()
