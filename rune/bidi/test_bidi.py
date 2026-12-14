"""Replay native paragraph analysis and measured visual runs against Rune."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, pack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.bidi.cases import FROZEN, HERE, ONLY, capture, cases, parse, separators, verify_rust
from rune.bidi.generate import data, generate
from rune.harness import ROOT, TARGETS, programs


def packet(raw, ends, mode=0, version=17):
    return (pack("<4i", len(raw), mode, version, len(ends)) + raw
            + pack(f"<{len(ends)}i", *ends))


def hard_ends(text):
    ends = []
    pos = 0
    for i, ch in enumerate(text):
        pos += len(ch.encode())
        if ch in "\n\u2028\u2029" or (ch == "\r" and text[i+1:i+2] != "\n"):
            ends.append(pos)
    return [*ends, pos]


def execute(cmd, request):
    result = run(cmd, input=request, capture_output=True, timeout=90)
    assert not result.returncode and not result.stderr, (result.stderr, len(result.stdout))
    return result.stdout


def decode(result, pos):
    base, n, count, runs = unpack_from("<4i", result, pos)
    assert base in (0, 1) and 0 <= runs <= count <= n <= 65536
    pos += 16
    levels = unpack_from(f"<{n}i", result, pos)
    pos += 4*n
    atoms = list(iter_unpack("<3i", result[pos:pos+12*count]))
    pos += 12*count
    spans = list(iter_unpack("<4i", result[pos:pos+16*runs]))
    return pos+16*runs, (base, levels, atoms, spans)


def walk(record, text, ends):
    base, levels, atoms, spans = record
    assert len(levels) == len(text) and all(0 <= x <= 126 for x in levels)
    scalar = {}
    pos = 0
    for c, level in zip(text, levels, strict=True):
        scalar[pos] = level
        pos += len(c.encode())
    starts = [a for a, _, _ in atoms]
    assert [b for _, b, _ in atoms] == (starts[1:]+[pos] if text else [])
    assert (not text and not atoms) or starts[0] == 0
    assert all(a < b and scalar[a] == level for a, b, level in atoms)
    rows = [[end] for end in ends]
    seen = []
    prev = -1
    for row, first, last, level in spans:
        assert 0 <= row < len(ends) and row >= prev and 0 <= first < last <= len(atoms)
        prev = row
        low = ends[row-1] if row else 0
        high = ends[row]
        assert low <= atoms[first][0] and atoms[last-1][1] <= high
        assert atoms[first][0] == low or atoms[first-1][2] != level
        assert atoms[last-1][1] == high or atoms[last][2] != level
        indices = range(first, last)
        for i in reversed(indices) if level % 2 else indices:
            a, b, l = atoms[i]
            assert level == l
            seen.append(i)
            rows[row].extend((a, b, level % 2))
    assert sorted(seen) == list(range(len(atoms)))
    return [(base, *levels), starts, *rows]


def replay(cmd, version, inputs, fresh):
    wraps = [list(map(int, s.split("{")[1].split("}")[0].split()))
             for s in (HERE/"wraps.kn").read_text().splitlines()]
    request = bytearray()
    stops = []
    for i, (text, mode, width) in enumerate(inputs):
        ends = hard_ends(text) if width == ONLY else wraps[i]
        request.extend(packet(text.encode(), ends, mode, version))
        stops.append(ends)
    result = execute(cmd, request)
    pos = 0
    buf = bytearray()
    for i, (text, mode, width) in enumerate(inputs):
        pos, record = decode(result, pos)
        fields = walk(record, text, stops[i])
        if width == ONLY:
            fields = fields[:2]
        line = " /".join("".join(f" {v}" for v in field) for field in fields).lstrip().encode()
        if fresh is not None:
            assert fresh[i] == line, (i, text, mode, width, fresh[i], line)
        buf.extend(line + b"\n")
    assert pos == len(result)
    assert sha256(buf).hexdigest() == FROZEN[version], (version, sha256(buf).hexdigest())
    return len(wraps), sum(map(len, wraps))


def stress(cmd, version, exe):
    # Keep allocation bounded while comparing shared suffixes across separators.
    inputs = list(separators())
    for start in range(0, len(inputs), 1000):
        rows = inputs[start:start+1000]
        fresh = capture(exe, rows).splitlines()
        request = b"".join(packet(t.encode(), hard_ends(t), m, version) for t, m, _ in rows)
        result = execute(cmd, request)
        pos = 0
        for (text, mode, _), line in zip(rows, fresh, strict=True):
            pos, record = decode(result, pos)
            levels, starts, *_ = walk(record, text, hard_ends(text))
            assert [list(levels), starts] == parse(line), (version, text, mode)
        assert pos == len(result)
    return len(inputs)


def controls(cmd):
    def check(text, ends=None, mode=0, version=17):
        if ends is None:
            ends = hard_ends(text)
        result = execute(cmd, packet(text.encode(), ends, mode, version))
        pos, record = decode(result, 0)
        assert pos == len(result)
        walk(record, text, ends)
        return record

    assert check("", mode=2) == (1, (), [], [])
    assert check("abc אבג 123")[3] == [(0, 0, 4, 0), (0, 8, 11, 2), (0, 4, 8, 1)]
    # A soft line can end in a neutral already resolved in the paragraph.
    assert check("aא ב", [4, 6])[3] == [(0, 0, 1, 0), (0, 1, 3, 1), (1, 3, 4, 1)]
    assert check("א\nx")[1] == (1, 1, 2) and check("x")[1] == (0,)
    assert check("\u2068א\u2069Z")[0] == 0
    assert check("\u2067"*63+"a")[1][-1] == 126
    for v, starts in [(17, [0, 1, 3]), (18, [0, 3])]:
        assert [a for a, _, _ in check("X\u05c8Y", version=v)[2]] == starts
    assert check("א👩🏽\u200d💻ב")[2] == [(0, 2, 1), (2, 17, 1), (17, 19, 1)]
    # A later run beginning with PDI can settle the earlier dot as R.
    assert check("א.\u2067x\n\u2067x\u2069א", mode=1)[1] == (1, 1, 1, 2, 0, 1, 2, 1, 1)
    assert check("a"*65536)[3] == [(0, 0, 65536, 0)]
    assert len(check("\n"*65536)[3]) == 65536


def negatives(cmd):
    simple = packet(b"abc", [3])
    bad = [(simple[:4], b"header"), (simple[:17], b"text"), (simple[:-1], b"lines"),
           (packet(b"abc", [3], mode=3), b"paragraph"),
           (packet(b"a", [1], version=19), b"grapheme request"),
           (packet(b"\xff", [1]), b"utf8"), (packet(b"\xc0\x80", [2]), b"utf8"),
           (packet(b"\xed\xa0\x80", [3]), b"utf8"),
           (packet(b"ab", [1]), b"incomplete"), (packet(b"a", [2]), b"cluster end"),
           (packet(b"a", [-1]), b"line end"), (packet(b"ab", [2, 1]), b"line end"),
           (packet(b"ab", [1, 1, 2]), b"line end"), (packet(b"a", [1, 1]), b"line end"),
           (packet(b"a\nx", [3]), b"crosses break"),
           (packet(("\u2067"*64).encode(), [192]), b"embedding limit"),
           (packet(("\u202a"*63).encode(), [189]), b"embedding limit")]
    for text, at in [("א", 1), ("a\u0301", 1), ("\r\n", 1), ("👩🏽\u200d💻", 8), ("🇦🇺", 4)]:
        raw = text.encode()
        bad.append((packet(raw, [at, len(raw)]), b"cluster end"))
    for size, rows in ((65537, 1), (-1, 1), (0, 0), (1, 3)):
        bad.append((pack("<4i", size, 0, 17, rows), b"header"))
    # Multiple unmatched isolates may link to a single long suffix.
    suffix = ("\u2067x\n"*10 + "\u2067x\u2069" + "a"*40000).encode()
    bad.append((packet(suffix, [*range(5, 51, 5), len(suffix)]), b"sequence limit"))
    for request, reason in bad:
        result = run(cmd, input=request, capture_output=True, timeout=10)
        assert result.returncode == 2 and not result.stdout and reason in result.stderr, (
            request[:40], reason, result.stderr)
    return len(bad)


def mutations(folder, arch):
    code = (HERE/"rules.kn").read_text() + (HERE/"main.kn").read_text()
    source = folder/"mutated.kn"
    for old, new in (("==rtl", "!=rtl"), ("left==right", "left!=right"),
                     ("int(c!=1)", "int(c==1)"), ("last-1-offset", "last-offset")):
        assert code.count(old) == 1
        source.write_text(code.replace(old, new))
        result = run([ROOT/"kern-cross", "--json", "build", source, "--target", arch,
                      "--strict", "--laws", HERE/"rules.laws.kn", "-o", folder/"mutated"],
                     capture_output=True, timeout=30)
        assert result.returncode and b"E34" in result.stdout+result.stderr, (old, result)


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--rust17", type=Path)
    parser.add_argument("--rust18", type=Path)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    if args.stress and not (args.rust17 or args.rust18):
        parser.error("stress requires a fresh Rust probe")
    inputs = list(cases())
    fresh = {}
    for version, exe in ((17, args.rust17), (18, args.rust18)):
        if exe:
            data(exe, version)
            fresh[version] = verify_rust(exe, version, inputs)
            print(version, "fresh Rune bidi capture matches", flush=True)
    if len(fresh) == 2:
        assert generate(args.rust17, args.rust18) == (HERE/"data.kn").read_text()
    for program in programs(HERE/"rules.kn"):
        program.check("bidi", [((0, 124, 1, 0, 0), 125), ((2, 125, 2, 0, 0), 126),
                               ((3, 3, 7, 1, 1), 5), ((3, 0, 0, 0, 0), -1)])
    run([ROOT/"kern-cross", "check", HERE/"wraps.kn"], check=True, timeout=30)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for arch, runner in TARGETS:
            mutations(folder, arch)
            binary = folder/arch
            run([ROOT/"kern-cross", "build", HERE/"bidi.kn", "--io", "--include",
                 HERE.parent, "--target", arch, "-o", binary], check=True, timeout=60)
            cmd = [*runner, binary]
            controls(cmd)
            print(arch, "12 controls,", negatives(cmd), "rejections, 4 mutations", flush=True)
            for v in (17, 18):
                layouts, lines = replay(cmd, v, inputs, fresh.get(v))
                print(arch, v, len(inputs), "paragraphs,", layouts, "layouts,", lines,
                      "visual lines", flush=True)
                if args.stress and v in fresh:
                    count = stress(cmd, v, args.rust17 if v == 17 else args.rust18)
                    print(arch, v, count, "separator stress cases", flush=True)


if __name__ == "__main__":
    main()
