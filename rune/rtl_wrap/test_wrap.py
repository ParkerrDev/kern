"""Differential checks for the native RTL paragraph and editing interface."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.bidi_hit.cases import bits
from rune.bidi_hit.test_hit import caret, hit
from rune.font.fixture import bank
from rune.harness import ROOT, TARGETS, programs
from rune.rtl.capture import execute, fonts, words
from rune.rtl_wrap.cases import CASES, HERE, capture, inputs, packet, replay, rust, stress
from rune.rtl_wrap.mixed import MIXED, mixed_stress, pairs, punctuation


LAYOUTS = "72d6a829d16b4427cc00ad054da15957cbc59c64800259b84bf831ba5ec70168"
ANSWERS = "8d4a0b69c655ad6633d3303bcb6529262496113dad464f495f6d8fd8d3d3e551"

MIXED_LAYOUTS = "2b25a197e5608647c2679661e5f373558b1b940be439fb05a81eb4b8e7b4f6cb"
MIXED_ANSWERS = "1e13e2b590c27ba505fee332fbd5a40c8e5057d280f67a1e3c8909ac5741f53c"


def rules():
    return "".join((HERE.parent/name).read_text()
                   for name in ("greedy/greedy.kn", "rtl/rules.kn", "rtl_wrap/rules.kn"))


def mutations(folder, arch):
    code = rules()+(HERE/"main.kn").read_text()
    src = folder/"bad.kn"
    for old, new in (("1-fits", "fits"), ("soft == 1", "soft == 0"),
                     ("kind == 1", "kind == 2"), ("i<last", "i<=last"), ("q+2", "q+1"),
                     ("33<=c", "34<=c"), ("enabled==1", "enabled==0"),
                     ("1642<=c<=1644", "1642<=c<=1645"), ("65<=c", "64<=c"),
                     ("script==1", "script==2")):
        assert code.count(old) == 1
        src.write_text(code.replace(old, new))
        result = run([ROOT/"kern-cross", "--json", "build", src, "--target", arch,
                      "--strict", "--laws", HERE/"rules.laws.kn", "-o", folder/"bad"],
                     capture_output=True, timeout=30)
        assert result.returncode and b"E34" in result.stdout+result.stderr, (old, result)


def build(arch, folder, source):
    path = folder/(source.stem+arch)
    run([ROOT/"kern-cross", "build", source, "--target", arch, "--include", HERE.parent,
         "--io", "-o", path], check=True, timeout=60)
    return path


def geometry_mutants(folder, arch, runner, cmd):
    case = ("بب بب بب", 0, 40, 16, 0)
    queries = [[caret(5), caret(5, 1), hit(16, 23), (2, 0, 10, 0)]]
    original, result = replay(cmd, [case], 17, queries)
    assert unpack_from("<I", original[0], 4)[0] == 3
    assert unpack_from("<I", result, 12)[0] == 1 and unpack_from("<I", result, 60)[0] == 0
    for old, new in (("free-spaces", "free+spaces"), ("baseline-ascent", "baseline-ascent+1")):
        part = (HERE/"metrics.kn").read_text()
        assert part.count(old) == 1
        source = folder/"mutant.kn"
        source.write_text((HERE/"wrap.kn").read_text().replace(
            '  include "rtl_wrap/metrics.kn"', part.replace(old, new)))
        changed = [*runner, build(arch, folder, source)]
        rows, answers = replay(changed, [case], 17, queries)
        assert rows != original and answers != result


def separator_selection(cmd):
    # U+2028 between two like letters follows their run. U+2029 resets
    # to the paragraph direction. Select only the separator in both orders.
    for version in (17, 18):
        lower = ("ب\u2028ب", 1, 24, 17, 5)
        upper = ("a\u2028a", 2, 24, 17, 5)
        cases = [lower, upper, ("ب\u2029ب", 1, 24, 17, 5), ("a\u2029a", 2, 24, 17, 5)]
        queries = [[(2, a, a+3, 0), (2, a+3, a, 0)] for a in (2, 1, 2, 1)]
        layouts, raw = replay(cmd, cases, version, queries)
        assert all(unpack_from("<II", row) == (0, 2) for row in layouts)
        boxes = list(iter_unpack("<2I4f", raw))
        assert len(boxes) == 8 and boxes[::2] == boxes[1::2]
        assert all(count == 1 and row == 0 for count, row, *_ in boxes)
        assert boxes[0][2] < boxes[0][4] == 0
        assert 24 == boxes[2][2] < boxes[2][4]
        assert 0 < boxes[4][2] < boxes[4][4]
        assert boxes[6][2] < boxes[6][4] < 24


def mixed_mutant(folder, arch, runner, cmd):
    case = ("س AV.txt", 0, 22, 16, 1)
    actions = [[caret(4), hit(10, 26), (2, 3, 5, 0)]]
    expected = replay(cmd, [case], 18, actions)
    part = (HERE.parent/"rtl/components.kn").read_text()
    old = "units+font_adjust(base,rt_base[next])"
    assert part.count(old) == 1
    source = folder/"unkerned.kn"
    source.write_text((HERE/"wrap.kn").read_text().replace(
        '  include "rtl/components.kn"', part.replace(old, "units+0*font_adjust(base,rt_base[next])")))
    changed = replay([*runner, build(arch, folder, source)], [case], 18, actions)
    assert changed[0] != expected[0] and changed[1] != expected[1]


def missing_hebrew(commands, version, exe):
    # Missing glyphs do not establish a supported run, even with advances.
    letters = "".join(chr(c) for c in range(0x5d0, 0x5eb))
    cases = [(letters, 0, 800, 16, 0), ("ok.txt ب "+letters, 0, 28, 16, 1)]
    if exe:
        layout, _ = capture(exe, cases)
        assert unpack_from("<4I", layout) == (0, 1, 27, 27)
        glyphs = layout[16+44+36*27:]
        assert [g for g, *_ in iter_unpack("<4I", glyphs)] == [0]*27
    for cmd in commands.values():
        layouts, results = replay(cmd, cases, version, [[caret(0)]]*2)
        assert layouts == [words(1, 0, 0, 0)]*2 and not results


def negatives(cmd):
    good = ("بَ ب", 0, 32, 16, 0)
    request = packet(good, 17)
    prefix = bank(fonts())
    bad = [(request[:11], b"header"), (request[:-1], b"text"),
           (request[:28]+b"\xff"+request[29:], b"utf8")]
    for index, value, reason in ((0, 4097, b"header"), (1, 3, b"bidi"), (2, 16, b"grapheme"),
                                 (3, 0, b"wrap"), (3, 129, b"wrap"), (4, 0, b"wrap"),
                                 (4, 65536, b"wrap"), (5, 2, b"wrap"), (6, 65537, b"header")):
        pos = 4*index
        bad.append((request[:pos]+words(value)+request[pos+4:], reason))
    for data, reason in bad:
        result = run(cmd, input=prefix+data, capture_output=True, timeout=15)
        assert result.returncode == 2 and reason in result.stderr and not result.stdout, result.stderr
    layout = execute(cmd, prefix+request)
    bad_queries = [(caret(1), b"boundary"), (caret(2), b"boundary"), (caret(0, 2), b"affinity"),
                   ((2, 0, 2, 0), b"boundary"), (hit(float("nan")), b"coordinate"),
                   ((3, 0, 0, 0), b"query"), ((0, 0, 0, bits(-1)), b"width")]
    for q, reason in [*bad_queries, (None, b"short hit")]:
        data = packet(good, 17, [q or caret(0)])
        result = run(cmd, input=prefix+(data if q else data[:-1]), capture_output=True, timeout=15)
        assert result.returncode == 2 and reason in result.stderr and result.stdout == layout, result.stderr
    return len(bad)+len(bad_queries)+1


def fallback(cmd):
    good = ("ب AV.2 ب", 0, 22, 16, 1)
    expected = [(5, ""), (3, "س\r\nب"), (1, "س\tب"), (1, "ب abc.é"), (1, "ب אב"),
                (1, "x.ب🙂"), (1, "ok ب\nname_1א"), (3, "ب x\u0301.txt"),
                (4, "ب a=>b"), (4, "ب =<"), (4, "a"*513), (4, "=<"*2048),
                (1, "ب id\x7f"), (1, "ب a\x00b"), (3, "ب x\u200dy"),
                (1, "ب\u2067س\u2069"), (2, "∈"), (3, "بَّ"), (3, "ب\u200d\u200c")]
    cases = [good, *((s, 2, 32, 16, 0) for _, s in expected), good]
    actions = [[caret(0), hit(1), (2, 0, 0, 0)]]*len(cases)
    layouts, results = replay(cmd, cases, 18, actions)
    clean, output = replay(cmd, [good], 18, actions[:1])
    assert layouts[0] == clean[0] == layouts[-1] and results == output*2
    assert layouts[1:-1] == [words(code, 0, 0, 0) for code, _ in expected]
    data = bank(fonts())+packet(cases[1], 17, actions[1])[:-1]
    bad = run(cmd, input=data, capture_output=True, timeout=15)
    assert bad.returncode == 2 and b"short skipped" in bad.stderr and bad.stdout == words(5, 0, 0, 0)
    for text, rows in (("\n"*4096, 4097), ("ب"*2048, 2048), ("A"*512, 512)):
        layouts, _ = replay(cmd, [(text, 2, 1, 16, 1)], 17)
        assert unpack_from("<3I", layouts[0]) == (0, rows, len(text))


def has_shared_glyph(raw):
    # Rune assigns part of a ligature advance to the following grapheme.
    # A newline also has no glyph, but its advance is zero.
    _, rows, atoms, _ = unpack_from("<4I", raw)
    start = 16+44*rows+12*atoms
    records = iter_unpack("<6I", raw[start:start+24*atoms])
    return any(width and not n for *_, width, n in records)


def symbols(commands, version, exe):
    for group in (pairs(), punctuation()):
        fallback_count = 0
        for i in range(0, len(group), 3500):
            cases = group[i:i+3500]
            expected = capture(exe, cases)
            for j, layout in enumerate(expected):
                if has_shared_glyph(layout):
                    expected[j] = words(4, 0, 0, 0)
                    fallback_count += 1
            for arch, cmd in commands.items():
                layouts, _ = replay(cmd, cases, version)
                for case, actual, wanted in zip(cases, layouts, expected, strict=True):
                    assert actual == wanted, (arch, case, actual[:16], wanted[:16])
        print(version, len(group), "punctuation layouts on both CPUs,", fallback_count,
              "explicit ligature fallbacks", flush=True)


def counts(layouts, queries):
    total = Counter(q[0] for actions in queries for q in actions)
    rows = [unpack_from("<I", layout, 4)[0] for layout in layouts]
    return sum(rows), sum(n > 1 for n in rows), total[0], total[1], total[2]


def compare(cmd, cases, version, reference, frozen):
    layouts, _ = replay(cmd, cases, version)
    if reference:
        for case, row, expected in zip(cases, layouts, reference[0], strict=True):
            assert row == expected, (case, row[:100], expected[:100])
    if frozen:
        assert sha256(b"".join(layouts)).hexdigest() == frozen[0]
    queries = [list(inputs(layout)) for layout in layouts]
    repeated, results = replay(cmd, cases, version, queries)
    assert repeated == layouts
    if reference:
        assert results == reference[1], (version, len(results), len(reference[1]))
    if frozen:
        assert sha256(results).hexdigest() == frozen[1]
    return counts(layouts, queries)


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rust17", type=Path)
    parser.add_argument("--rust18", type=Path)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    if args.stress and not (args.rust17 or args.rust18):
        parser.error("stress needs a Rust probe")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        source = folder/"rules.kn"
        source.write_text(rules())
        for p in programs(source, laws=HERE/"rules.laws.kn", main=(HERE/"main.kn").read_bytes()):
            p.check("wrap", [((1, 3, 2, 1, 0, 0, 1), 2), ((3, 10, 0, 0, 0, 0, 0), 3)])
        commands = {}
        for arch, runner in TARGETS:
            mutations(folder, arch)
            cmd = [*runner, build(arch, folder, HERE/"wrap.kn")]
            commands[arch] = cmd
            geometry_mutants(folder, arch, runner, cmd)
            separator_selection(cmd)
            mixed_mutant(folder, arch, runner, cmd)
            fallback(cmd)
            print(arch, negatives(cmd), "refusals, 13 mutants, fallback and capacity checks", flush=True)
        for v, exe in ((17, args.rust17), (18, args.rust18)):
            missing_hebrew(commands, v, exe)
            if args.stress and exe:
                symbols(commands, v, exe)
        batches = [(CASES, (LAYOUTS, ANSWERS)), (MIXED, (MIXED_LAYOUTS, MIXED_ANSWERS))]
        if args.stress:
            batches.extend([(stress(), None), (mixed_stress(), None)])
        for cases, frozen in batches:
            for v, exe in ((17, args.rust17), (18, args.rust18)):
                if not exe and not frozen:
                    continue
                reference = None
                if exe:
                    layouts = capture(exe, cases)
                    queries = [list(inputs(row)) for row in layouts]
                    reference = layouts, rust(exe, cases, queries)
                for arch, cmd in commands.items():
                    result = compare(cmd, cases, v, reference, frozen)
                    print(arch, v, len(cases), "layouts, rows/multiline/carets/hits/selections", result, flush=True)


if __name__ == "__main__":
    main()
