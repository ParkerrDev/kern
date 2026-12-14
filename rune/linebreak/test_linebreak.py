"""Compare scalar opportunities and final byte ranges on both Linux targets."""
from hashlib import sha256
from itertools import product
import os
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.font.fixture import bank, inter
from rune.harness import ROOT, TARGETS, programs
from rune.linebreak.cases import HERE, SAMPLES, SOFT, WIDTHS, strings


def request(text, atoms=None, width=0, mode=0):
    raw = text.encode()
    count = -1 if atoms is None else len(atoms)
    body = b"".join(pack("<ii", *atom) for atom in (atoms or ()))
    return pack("<4i", len(raw), count, width, mode)+raw+body


def replay(cmd, raw):
    result = run(cmd, input=raw, capture_output=True, timeout=60)
    if result.returncode or result.stderr:
        raise AssertionError((len(result.stdout), result.stderr, result.returncode))
    return result.stdout


def flags(cmd, texts):
    raw = replay(cmd, b"".join(map(request, texts)))
    pos = 0
    decisions = bytearray()
    for text in texts:
        n, = unpack_from("<i", raw, pos)
        assert n == len(text), (text, n)
        decisions.extend(raw[pos+4:pos+4+n])
        pos += n+4
    assert pos == len(raw)
    return decisions


def layouts():
    rows = iter((HERE/"reference.kn").read_text().splitlines())
    for i, text in enumerate(SAMPLES):
        assert next(rows) == f"list lb_atoms{i} {{"
        count, *words = map(int, next(rows).split())
        atoms, pos = [], 0
        for end, advance, hard in zip(*[iter(words)]*3, strict=True):
            chunk = text.encode()[pos:end].decode()
            assert hard == int(chunk in ("\n", "\r", "\r\n", "\u2028", "\u2029"))
            atoms.append((end, advance))
            pos = end
        assert pos == len(text.encode()) and len(atoms) == count
        assert next(rows) == "}" and next(rows) == f"list lb_lines{i} {{"
        for mode, width in product((0, 1), WIDTHS):
            n, *ends = map(int, next(rows).split())
            assert n == len(ends)
            yield (text, mode, width), request(text, atoms, width*1024, mode), ends
        assert next(rows) == "}"
    assert next(rows, None) is None


def check_lines(cmd):
    tests = list(layouts())
    assert len(tests) == 1044
    tests += [
        ("exact fit", request("漢字", [(3,4),(6,4)],8), [6]),
        ("overflow", request("漢字", [(3,4),(6,4)],7), [3,6]),
        ("combined", request("e\u0301b", [(3,5),(4,5)],1,1), [3,4]),
        ("join", request("👩🏽\u200d💻b", [(15,5),(16,5)],1,1), [15,16]),
        ("ligature", request("ffi", [(3,20)],1,1), [3]),
        ("crlf", request("\r\n", [(2,0)]), [2,2]),
        ("word joiner", request("漢\u2060字", [(3,1),(6,0),(9,1)],1), [9]),
        ("limit", request("\n"*65536, [(i+1,0) for i in range(65536)]), [*range(1,65537),65536]),
    ]
    out = replay(cmd, b"".join(raw for _, raw, _ in tests))
    pos = 0
    for name, _, expected in tests:
        n, = unpack_from("<i", out, pos)
        actual = list(unpack_from(f"<{n}i", out, pos+4))
        assert actual == expected, (name, actual[:16], expected[:16])
        pos += 4*(n+1)
    assert pos == len(out)
    return len(tests)


def rejections(cmd):
    bad = [b"a", pack("<4i", -1,0,0,0), pack("<4i",65537,0,0,0),
           pack("<4i",0,-2,0,0), request("x", [(1,1),(2,1)]),
           request("x")[:-1], request("x", [(1,1)])[:-1],
           request("x", width=1), request("", [], -1), request("x", [(1,0)], 1, 2),
           request("x", [(1,-1)]), request("x", []), request("xy", [(1,1)]),
           request("xy", [(1,1),(1,2)]), request("x", [(2,0)]),
           request("é", [(1,1),(2,1)]), request("\r\n", [(1,0),(2,0)]),
           request("a\n", [(2,1)]), request("\nb", [(2,1)]), request("ภาษาไทย")]
    for raw in (b"\x80", b"\xc0\x80", b"\xe2\x82", b"\xed\xa0\x80", b"\xf4\x90\x80\x80"):
        bad.append(pack("<4i",len(raw),-1,0,0)+raw)
    for raw in bad:
        result = run(cmd, input=raw, capture_output=True, timeout=10)
        assert result.returncode == 2 and result.stderr and not result.stdout, (raw, result)
    result = run(cmd, input=request("")*65537, capture_output=True, timeout=30)
    assert result.returncode == 2 and b"limit" in result.stderr and result.stdout == bytes(4*65536)
    return len(bad)+1


def build(folder, arch, runner):
    exe = Path(folder)/f"linebreak.{arch}"
    run([ROOT/"kern-cross", "build", HERE/"linebreak.kn", "--target", arch, "--io",
         "--include", HERE.parent, "-o", exe], check=True, timeout=40)
    return [*runner, exe]


def shape(folder, arch, runner):
    exe = Path(folder)/f"shape.{arch}"
    run([ROOT/"kern-cross", "build", HERE/"shape.kn", "--target", arch, "--io",
         "--include", HERE.parent, "-o", exe], check=True, timeout=40)
    if "RUNE_ROOT" not in os.environ:
        print("Set RUNE_ROOT for the optional native Inter replay")
        return
    fonts = bank(inter(Path(os.environ["RUNE_ROOT"])))

    def style(text, mode=0, width=40):
        raw = text.encode()
        return pack("<iiifiiii", 0,3,400,16,0,len(raw),width*16384,mode)+raw

    # One Inter family. Uncovered Han uses glyph zero. Missing marks reject.
    subset = {SAMPLES[i] for i in (0,1,2,3,4,5,6,7,8,9,11,19,20,21,22,23,29,37,
                                   41,42,52,54,55,56,57)}
    rows = [(name, ends) for name, _, ends in layouts() if name[0] in subset]
    assert len(rows) == 450
    cmd = [*runner, exe]
    out = replay(cmd, fonts + b"".join(style(*name) for name, _ in rows))
    pos = 0
    for name, expected in rows:
        n, = unpack_from("<i", out, pos)
        actual = list(unpack_from(f"<{n}i", out, pos+4))
        assert actual == expected, (name, actual, expected)
        pos += 4+n*4
    assert pos == len(out)
    for text, reason in (("漢\u0301字", b"missing glyph"), ("🙂", b"unsupported shaping")):
        result = run(cmd, input=fonts+style(text), capture_output=True, timeout=10)
        assert result.returncode == 2 and not result.stdout and reason in result.stderr
    print(arch, "450 native font layouts and 2 shaping rejections")


def main():
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    for program in programs(HERE/"rules.kn"):
        program.check("rules", [((0,65,45,49,0),1), ((0,-1,45,49,1),0),
                                ((0,0,32,10,1),0), ((0,0,0,0,2),-1)])
    for fixture in ("data.kn", "reference.kn"):
        run([ROOT/"kern-cross", "check", HERE/fixture], check=True, timeout=30)
    texts = list(strings())
    with TemporaryDirectory() as folder:
        for arch, runner in TARGETS:
            cmd = build(folder, arch, runner)
            soft = flags(cmd, texts)
            assert len(soft) == 122867 and sha256(soft).hexdigest() == SOFT
            print(arch, len(soft), "opportunities checked,", check_lines(cmd), "layouts,",
                  rejections(cmd), "rejections", flush=True)
            shape(folder, arch, runner)


if __name__ == "__main__":
    main()
