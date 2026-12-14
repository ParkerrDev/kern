"""Compare per-key states and both strict vertical landings to pinned Rune."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs
from rune.rtl_nav.cases import (
    FREE, HERE, batches, capture, execute, packet, replay, request, steps, traces, words,
    layout_end, records, states,
)
from rune.rtl_wrap.test_wrap import build


FROZEN = {
    17: "9f98c21b6bb65046cba8c1378e8e65c1fb5c6a1a532af56c3f46755139addfb8",
    18: "70693f692b69e83e9e76f952c9bc024abb1e0354eb80a6ebf2359591e20ddcec",
}
EXAMPLE = ("سَلام AV.txt", 0, 72, 17, 1)


def laws(tmp):
    src = tmp/"rules.kn"
    code = (HERE.parent/"visual/rules.kn").read_text()+(HERE/"rules.kn").read_text()
    src.write_text(code)
    main = (HERE/"main.kn").read_text()
    spec = HERE/"rules.laws.kn"
    for prog in programs(src, laws=spec, main=main.encode()):
        prog.check("navigation", [((0, 1, 0, 0, 1), 1), ((1, 4, 8, 0, 1), 5)])
        mutant = tmp/"mutant.kn"
        for old, new in (("ordered==right", "ordered!=right"), ("int(right!=rtl)", "int(right==rtl)"),
                         ("max(0,i-1)", "max(0,i-2)"), ("version==17 { side", "version==18 { side"),
                         ("3414163456", "3414163455"), ("extend==0", "extend==1")):
            assert code.count(old) == 1
            mutant.write_text(code.replace(old, new)+main)
            result = run([ROOT/"kern-cross", "--json", "build", mutant, "--target", prog.arch,
                          "--strict", "--laws", spec, "-o", tmp/"bad"],
                         capture_output=True, timeout=30)
            assert result.returncode and b"E34" in result.stdout+result.stderr, (old, result)


def mutations(tmp, arch, runner, cmd):
    batch = [(EXAMPLE, list(traces(EXAMPLE[0])))]
    original = replay(cmd, batch, 17)
    driver = (HERE/"nav.kn").read_text()
    motion = (HERE/"motion.kn").read_text()
    for old, new in (("base == 1 || bh_mixed == 1", "base == 1 && bh_mixed == 0"),
                     ("goal = nv_landing[0].goal", "goal = 4294967295"),
                     ("bh_affinity(row,to)", "0")):
        assert motion.count(old) == 1
        src = tmp/"mutated.kn"
        src.write_text(driver.replace('  include "rtl_nav/motion.kn"', motion.replace(old, new)))
        altered = replay([*runner, build(arch, tmp, src)], batch, 17)
        assert altered != original, old


def negative(cmd):
    text = "بَ AV"
    case = (text, 0, 32, 16, 1)
    trace = (0, 4, 0, FREE, ((1, 0),))
    raw = bytes(packet(case, [trace], 18))
    prefix = request([], 18)
    clean = execute(cmd, prefix+raw)
    layout = clean[:layout_end(clean)]
    header = 28+len(text.encode())
    tests = [(raw[:11], b"header", b""), (raw[:header-1], b"text", b""),
             (raw[:28]+b"\xff"+raw[29:], b"utf8", b""),
             (raw[:header+6], b"short navigation trace", layout),
             (raw[:-1], b"short navigation keys", layout)]
    for i, value, reason in ((0, 4097, b"header"), (1, 3, b"bidi"), (2, 19, b"grapheme"),
                             (3, 0, b"wrap"), (4, 65536, b"wrap"), (5, 2, b"wrap"),
                             (6, 0, b"header"), (6, 4097, b"header")):
        tests.append((raw[:4*i]+words(value)+raw[4*i+4:], reason, b""))
    for i, value, reason in ((0, 1, b"boundary"), (1, 2, b"boundary"), (0, 12, b"boundary"),
                             (2, 2, b"state"), (3, 0x7fc00000, b"state"),
                             (3, 0xff800000, b"state"), (3, 0xcb800001, b"state"),
                             (4, 0, b"length"), (4, 65, b"length"), (5, 6, b"key"),
                             (6, 4, b"key"), (6, 8, b"motion")):
        off = header+i*4
        tests.append((raw[:off]+words(value)+raw[off+4:], reason, layout))
    late = (*trace[:4], ((1, 0), (0, 9)))
    tests.append((packet(case, [trace, late], 18), b"motion", clean))
    empty = packet(("", 0, 10, 16, 1), [trace], 18)
    fallback = words(5, 0, 0, 0)
    tests.append((empty[:-1], b"short navigation keys", fallback))
    tests.append((empty*257, b"batch limit", fallback*256))
    for data, reason, expected in tests:
        result = run(cmd, input=prefix+data, capture_output=True, timeout=15)
        assert result.returncode == 2 and reason in result.stderr and result.stdout == expected, (
            reason, result.returncode, result.stderr, len(result.stdout))
    return len(tests)


def controls(cmd):
    seq = ((5, 0), (4, 0))
    trace = (0, 0, 0, FREE, seq)
    for version in (17, 18):
        original = states(replay(cmd, [(EXAMPLE, [trace])], version))
        assert unpack_from("<3I", original) == (11, 11, int(version == 17))
        assert unpack_from("<I", original, 16)[0] == int(version == 18)
        assert unpack_from("<I", original, 48)[0] == (0 if version == 17 else 11)
        bad = [(5, ""), (1, "AV ב אב"), (3, "a\u0301"), (4, "ب a=>b"), (1, "ب\tAV")]
        cases = [(EXAMPLE, [trace])]+[((t, 0, 21, 16, 1), [trace]) for _, t in bad]+[(EXAMPLE, [trace])]
        out = execute(cmd, request(cases, version))
        good = execute(cmd, request([(EXAMPLE, [trace])], version))
        assert out == good+b"".join(words(s, 0, 0, 0) for s, _ in bad)+good
        # Save the first step's complete state and restore before the next
        # key. Include a negative preferred x from an overflowing RTL line.
        for case in (("بببب\nx\nبببب", 2, 1, 16, 0), EXAMPLE):
            keys = ((3, 1), (3, 1), (2, 0), (2, 1))
            start = 8 if case[2] == 1 else 4
            whole = replay(cmd, [(case, [(start, start, 0, FREE, keys)])], version)
            state = unpack_from("<4I", whole)
            if case[2] == 1:
                assert 0x80000000 < state[3] < FREE
            restored = replay(cmd, [(case, [(*state, keys[1:])])], version)
            assert restored == whole[len(next(records(whole))):]
    full = replay(cmd, [(EXAMPLE, [trace]*4096)], 18)
    assert full == replay(cmd, [(EXAMPLE, [trace])], 18)*4096
    limit = ("\n"*4096, 2, 1, 16, 1)
    replay(cmd, [(limit, [(0, 4096, 0, FREE, ((2, 1),)*64)])], 18)


def compare(commands, version, exe, stress):
    totals = [0, 0, 0]
    digests = {arch: sha256() for arch in commands}
    for batch in batches(stress):
        totals[0] += len(batch)
        totals[1] += sum(len(rows) for _, rows in batch)
        totals[2] += sum(steps(rows) for _, rows in batch)
        expected = capture(exe, batch) if exe else None
        for arch, cmd in commands.items():
            actual = replay(cmd, batch, version)
            if expected is not None and actual != expected:
                for index, (a, b) in enumerate(zip(records(actual), records(expected), strict=True)):
                    if a != b:
                        raise AssertionError((arch, version, batch[0][0], index, a, b))
            digests[arch].update(actual)
    for arch, digest in digests.items():
        if not stress:
            assert digest.hexdigest() == FROZEN[version], (arch, version, digest.hexdigest())
        print(arch, version, "layouts, traces, key transitions", *totals, flush=True)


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
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        laws(tmp)
        commands = {}
        for arch, runner in TARGETS:
            cmd = [*runner, build(arch, tmp, HERE/"nav.kn")]
            commands[arch] = cmd
            controls(cmd)
            mutations(tmp, arch, runner, cmd)
            print(arch, negative(cmd), "refusals, 9 mutants, restore and fallback checks", flush=True)
        for v, exe in ((17, args.rust17), (18, args.rust18)):
            compare(commands, v, exe, False)
            if args.stress and exe:
                compare(commands, v, exe, True)


if __name__ == "__main__":
    main()
