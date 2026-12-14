"""Differential checks for the native RTL paragraph and editing interface."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.bidi_hit.cases import bits
from rune.bidi_hit.test_hit import caret, hit
from rune.font.fixture import bank
from rune.harness import ROOT, TARGETS, programs
from rune.rtl.capture import execute, fonts, words
from rune.rtl_wrap.cases import CASES, HERE, capture, inputs, packet, replay, rust, stress


LAYOUTS = "72d6a829d16b4427cc00ad054da15957cbc59c64800259b84bf831ba5ec70168"
ANSWERS = "8d4a0b69c655ad6633d3303bcb6529262496113dad464f495f6d8fd8d3d3e551"


def rules():
    return (HERE.parent/"greedy/greedy.kn").read_text()+(HERE/"rules.kn").read_text()


def mutations(folder, arch):
    code = rules()+(HERE/"main.kn").read_text()
    src = folder/"bad.kn"
    for old, new in (("1-fits", "fits"), ("soft == 1", "soft == 0"),
                     ("kind == 1", "kind == 2"), ("i<last", "i<=last"), ("q+2", "q+1")):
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
    good = ("ب 12 ب", 0, 22, 16, 1)
    expected = [(5, ""), (3, "س\r\nب"), (1, "س\tب"), (1, "ب abc"), (1, "ب אב"),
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
    for text, rows in (("\n"*4096, 4097), ("ب"*2048, 2048)):
        layouts, _ = replay(cmd, [(text, 2, 1, 16, 1)], 17)
        assert unpack_from("<3I", layouts[0]) == (0, rows, len(text))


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
        assert sha256(b"".join(layouts)).hexdigest() == LAYOUTS
    queries = [list(inputs(layout)) for layout in layouts]
    repeated, results = replay(cmd, cases, version, queries)
    assert repeated == layouts
    if reference:
        assert results == reference[1], (version, len(results), len(reference[1]))
    if frozen:
        assert sha256(results).hexdigest() == ANSWERS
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
            fallback(cmd)
            print(arch, negatives(cmd), "refusals, 7 mutants, fallback and capacity checks", flush=True)
        batches = [CASES]
        if args.stress:
            batches.append(stress())
        for cases in batches:
            for v, exe in ((17, args.rust17), (18, args.rust18)):
                if not exe and cases is not CASES:
                    continue
                reference = None
                if exe:
                    layouts = capture(exe, cases)
                    queries = [list(inputs(row)) for row in layouts]
                    reference = layouts, rust(exe, cases, queries)
                for arch, cmd in commands.items():
                    result = compare(cmd, cases, v, reference, cases is CASES)
                    print(arch, v, len(cases), "layouts, rows/multiline/carets/hits/selections", result, flush=True)


if __name__ == "__main__":
    main()
