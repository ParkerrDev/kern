"""Check cluster fallback, composition and anchor positioning on both machines."""
import os
from pathlib import Path
from struct import pack
from subprocess import run
from tempfile import TemporaryDirectory

from rune.font.compositions import pairs
from rune.font.fixture import HERE, ROOT, bank, value
from rune.font.synthetic import layout, sfnt, tables, words
from rune.font.unicode_fixture import fonts, reference, request, responses
from rune.font.wrap import breaks, build_greedy
from rune.harness import TARGETS, programs


def face(mapping, weight=400, mark=None):
    fields = [12 << 16, 16+12*len(mapping), 0, len(mapping)]
    for scalar, gid in sorted(mapping.items()):
        fields.extend([scalar, scalar, gid])
    data = tables(weight)
    data["cmap"] = words(0, 1, 3, 10, 0, 12) + pack(f">{len(fields)}I", *fields)
    data["hmtx"] = words(500, 0, 300, 0, 600, 0, 0)
    if mark is not None:
        data["GPOS"] = layout(b"mark", 4, mark)
    return sfnt(data)


def synthetic(command):
    # Both faces cover A. Only the second face maps the combining acute.
    anchor = words(1, 12, 18, 1, 24, 36, 1, 1, 3, 1, 1, 2,
                   1, 0, 6, 1, 100, 200, 1, 4, 1, 350, 750)
    primary = face({65: 2, 0x20000: 1})
    second = face({65: 2, 769: 3, 937: 1}, 500, anchor)
    third = face({65: 1, 193: 3, 937: 2}, 600)
    start = bank([primary, second, third])
    stack = ((0, 1), (1, 1), (2, 1))
    cases = [request("AΩA", stack), request("A\u0301", stack),
             request("A\u0301", ((0, 1), (2, 1), (1, 1))),
             request("A", ((0, 3),), weight=550), request("中", stack),
             request("\U00020000"), request(""), request("A"*4096),
             request("A" + "\u0301"*7, stack), request("A\nΩ", stack),
             request("A\nA", strict=1), request("Ω", ((0, 1),)*7+((1, 1),))]
    rows = list(responses(command, start+b"".join(cases)))
    assert len(rows) == len(cases)
    assert [s[0] for s in rows[0][2]] == [0, 1, 0]
    assert [c[1] for c in rows[0][1]] == [1, 3, 4]
    assert rows[1][2] == [(1, 0, 2, 0)]
    mark, = rows[1][3][1:]
    assert mark[:2] == (3, 0)
    assert abs(value(mark[2])+5.6) < 1e-5 and abs(value(mark[3])+8.8) < 1e-5
    assert rows[2][2] == [(2, 0, 1, 0)] and rows[2][3][0][0] == 3
    assert rows[3][0][0] == 2 and rows[3][3][0][0] == 1
    assert rows[4][2] == [(0, 0, 1, 1)] and value(rows[4][0][-1]) == 8
    assert rows[5][1][0][:3] == (0, 4, 1)
    assert rows[6][1:] == ([], [], [])
    assert len(rows[7][1]) == 4096
    assert rows[8][2] == [(1, 0, 8, 0)]
    assert rows[9][1][1][5] == 2 and rows[9][2][1][2] == 0

    assert rows[10][2] == [(0, 0, 1, 0), (0, 1, 0, 0), (0, 1, 1, 0)]
    assert rows[11][2] == [(1, 0, 1, 0)]
    bad = [(request("中", stack, strict=1), b"missing glyph"),
           (request("X", strict=1), b"missing glyph"),
           (request("A\u0301"), b"missing glyph"),
           (request("A"+"\u0301"*8, stack), b"mark limit"),
           (request("x", strict=2), b"invalid unicode"),
           (request("A", stack*3), b"fallback count"),
           (request("A", ((0, 1), (3, 1))), b"face request"),
           (request("A", stack)[:-3], b"short"),
           (request("A"*4097), b"text length"),
           (request(b"\xf4\x90\x80\x80"), b"utf8"),
           (request(" \u0301"), b"mark base"),
           (request("א"), b"unsupported shaping"),
           (request("👁"), b"unsupported shaping"),
           (request("a\u200d"), b"unsupported shaping"),
           (request("a\ufe0f"), b"unsupported shaping")]
    invalid = [(start+req, reason) for req, reason in bad]
    for broken, reason in [(anchor[:-2], b"range"), (anchor[:26]+words(1)+anchor[28:], b"class"),
                           (anchor[:30]+words(3)+anchor[32:], b"anchor")]:
        invalid.append((bank([face({65: 2, 769: 3}, mark=broken)]) + request("A\u0301"), reason))
    for raw, reason in invalid:
        result = run(command, input=raw, capture_output=True, timeout=10)
        if result.returncode != 2 or result.stdout or reason not in result.stderr:
            raise AssertionError((reason, result.stderr, result.stdout[:48]))
    return len(cases), len(invalid)


def wrap(command, greedy, faces):
    (_, clusters, _, _), = responses(command, bank(faces)+request("a\u0301 b c", ((1, 1),)))
    expected, cases = [], []
    for line in (HERE.parent / "greedy/reference.kn").read_text().splitlines():
        _, name, _, *fields, _ = line.split()
        if name.startswith("line12_"):
            _, anywhere, width = name.split("_")
            cases.append((clusters, int(width), int(anywhere)))
            expected.append(list(map(int, fields)))
    assert len(cases) == 22 and list(breaks(greedy, cases)) == expected
    # Remove the only face covering this mark. Partial coverage must fail.
    data = request("x\u030b", ((1, 1), (0, 1)))
    (_, _, sources, _), = responses(command, bank(faces)+data)
    assert sources == [(0, 0, 2, 0)]
    bad = bank(faces) + request("x\u030b", ((1, 1),))
    rejected = run(command, input=bad, capture_output=True, timeout=10)
    assert rejected.returncode == 2 and not rejected.stdout and b"missing glyph" in rejected.stderr


def main():
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    table = (HERE / "compositions.kn").read_text().splitlines()
    assert [tuple(map(int, row.split())) for row in table if row.strip()[0].isdigit()] == sorted(pairs())
    for program in programs(HERE / "unicode_rules.kn", main=(HERE / "unicode_main.kn").read_bytes()):
        program.check("fallback", [((0, -1, 2, 1, 2), -1), ((0, -1, 2, 2, 2), 2),
                                   ((1, 0, 0, 0, 0), 1), ((2, 230, 230, 0, 0), 0)])
    checkout = Path(os.environ.get("RUNE_ROOT", ROOT / ".research/rune"))
    actual = fonts(checkout) if "RUNE_ROOT" in os.environ or checkout.is_dir() else None
    if not actual:
        print("Set RUNE_ROOT to replay the Unicode shaping reference")
    with TemporaryDirectory() as folder:
        for arch, runner in TARGETS:
            exe = Path(folder) / f"unicode.{arch}"
            run([ROOT / "kern-cross", "build", HERE / "unicode.kn", "--include", HERE,
                 "--target", arch, "--io", "-o", exe], check=True, timeout=45)
            command = [*runner, exe]
            good, bad = synthetic(command)
            print(arch, good, "synthetic runs,", bad, "rejections")
            if actual:
                assert reference(command, actual) == 48
                wrap(command, [*runner, build_greedy(folder, arch)], actual)
                print(arch, "48 Unicode runs and 22 combining-mark paragraphs")


if __name__ == "__main__":
    main()
