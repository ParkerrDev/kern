"""Differential replay of primary carets, presses, visual steps and selection fragments."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, pack, unpack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.bidi_hit.cases import CASES, FROZEN, HERE, bits, frozen, px, queries, split, stress, verify, words
from rune.harness import ROOT, TARGETS, programs


def execute(cmd, raw):
    result = run(cmd, input=raw, capture_output=True, timeout=90)
    assert not result.returncode and not result.stderr, (result.returncode, result.stderr)
    return result.stdout


def reject(cmd, request, reason):
    r = run(cmd, input=request, capture_output=True, timeout=10)
    assert r.returncode == 2 and not r.stdout and reason in r.stderr, (
        request[:60], reason, r.returncode, len(r.stdout), r.stderr)


def packet(raw, lines, atoms, actions, mode=0, version=17):
    return (words([len(raw), mode, version, len(atoms), len(lines), len(actions)]) + raw
            + b"".join(map(words, [*lines, *atoms, *actions])))


def end_of(data, pos, actions):
    for op, *_ in actions:
        pos += 4+20*unpack_from("<I", data, pos)[0] if op == 2 else 48
    return pos


def replay(cmd, v, samples, layouts, fresh, extended=False):
    request = bytearray()
    expected = bytearray()
    offset = 0
    counts = [0, 0, 0]
    for i, ((text, mode, _), layout) in enumerate(zip(samples, layouts, strict=True)):
        lines, atoms = split(layout)
        actions = list(queries(layout))
        req = packet(text.encode(), lines, atoms, actions, mode, v)
        end = 0 if fresh is None else end_of(fresh, offset, actions)
        if extended and i in (332, 397):
            # L1 resets the space but leaves ZWNJ at a different level.
            # Parley splits this grapheme. No valid caret exists between them.
            assert text.endswith(" \u200c") and atoms[-2][0] == len(text.encode())-3
            reject(cmd, req, b"grapheme count")
        else:
            request.extend(req)
            if fresh is not None:
                expected.extend(fresh[offset:end])
            for op, *_ in actions:
                counts[op] += 1
        offset = end
    result = execute(cmd, request)
    if fresh is not None:
        assert offset == len(fresh)
        assert result == expected, (v, len(result), len(expected), sha256(result).hexdigest())
    if not extended:
        assert sha256(result).hexdigest() == FROZEN
    return counts


def line(stop, advance, origin=0, top=0, bottom=10, newline=0):
    return [stop, *map(bits, (origin, advance, top, bottom, top, bottom, newline))]


def atom(end, width=10):
    return end, bits(width)


def caret(at, side=0):
    return 0, at, side, bits(1)


def hit(x, y=5):
    return 1, bits(x), bits(y), bits(1)


def controls(cmd):
    raw = "aאב1".encode()
    atoms = [atom(i) for i in (1, 3, 5, 6)]
    lines = [line(6, 40)]
    actions = [hit(11), hit(15), hit(15.25), caret(3), caret(5, 1)]
    first, tie, after, a, b = iter_unpack("<12i", execute(cmd, packet(raw, lines, atoms, actions)))
    assert first[:5] == tie[:5] == (1, 0, 5, 0, bits(10))
    assert after[:5] == (5, 0, 5, 0, bits(20))
    assert a[4] == bits(30) and a[8:] == (6, 0, -1, -1)
    assert b[4] == bits(20) and b[8:] == (1, 0, 6, 0)
    for x, y in ((0, 3), (3, 0)):
        reply = execute(cmd, packet(raw, lines, atoms, [(2, x, y, 0)]))
        assert unpack("<11I", reply) == (2, 0, 0, 0, bits(10), bits(10),
                                        0, bits(30), 0, bits(40), bits(10))
    # Adjacent rows share a byte. In the gap an exact vertical tie goes up.
    rows = [line(3, 20, 3), line(6, 20, 2, 14, 24)]
    rows[0][6] = bits(16)
    rows[1][5] = bits(8)
    result = execute(cmd, packet(raw, rows, atoms, [caret(3, 1), caret(3), hit(25, 12), hit(4, 12.25)]))
    up, down, gap, low = iter_unpack("<12i", result)
    assert up[3:5] == (0, bits(23)) and down[3:5] == (1, bits(2))
    assert gap[:2] == (3, 1) and low[3] == 1
    reply = execute(cmd, packet(raw, rows, atoms, [(2, 0, 6, 0)]))
    assert unpack("<11I", reply) == (2, 0, bits(3), 0, bits(23), bits(14),
                                    1, bits(2), bits(14), bits(22), bits(24))
    # Zero-width stops tie by logical byte in paragraph direction.
    for mode, before, after in ((1, 0, 2), (2, 2, 0)):
        answer = execute(cmd, packet(b"ab", [line(2, 0)], [atom(1, 0), atom(2, 0)],
                                     [caret(1)], mode))
        assert unpack("<12i", answer)[8::2] == (before, after)
    empty = execute(cmd, packet(b"", [line(0, 0, 4)], [], [hit(5), caret(0), (2, 0, 0, 0)]))
    assert unpack_from("<12i", empty)[:5] == (0, 0, -1, 0, bits(4)) and empty[-4:] == bytes(4)
    # Exact maximum input, with every stop tied and descending.
    n = 65536
    reply = execute(cmd, packet(b"a"*n, [line(n, 0)], [atom(i+1, 0) for i in range(n)],
                                [caret(n//2)], 2))
    assert unpack("<12i", reply)[8::2] == (n//2+1, n//2-1)


def negatives(cmd):
    def unit(action=caret(0), row=None, width=10):
        return packet(b"a", [row or line(1, 10)], [atom(1, width)], [action])

    base = unit()
    bad = [(base[:9], b"header"), (base[:24], b"text"), (base[:32], b"lines"),
           (base[:58], b"atoms"), (base[:-1], b"query"), (unit(caret(2)), b"boundary"),
           (unit(caret(0, 2)), b"affinity"), (unit((2, 1, 0, 1)), b"query"),
           (unit((3, 0, 0, 0)), b"query"), (unit(row=line(1, 20)), b"advance"),
           (unit(row=line(1, 10, top=10)), b"band"), (unit(width=-1), b"width"),
           (unit(row=line(1, 10, newline=1)), b"newline"),
           (packet(b"a", [line(1, 10)], [atom(0)], [caret(0)]), b"grapheme end"),
           (packet(b"\xff", [line(1, 10)], [atom(1)], [caret(0)]), b"utf8"),
           (packet(b"\n", [line(1, 0)], [atom(1, 0)], [caret(0)]), b"newline"),
           (packet(b"ab", [line(1, 10), line(2, 10)], [atom(1), atom(2)], [caret(0)]), b"band"),
           (packet(b"ab", [line(1, 10)], [atom(1), atom(2)], [caret(0)]), b"incomplete")]
    for value in (float("nan"), float("inf"), -float("inf"), 16777218):
        bad.extend([(unit(hit(value)), b"coordinate"), (unit(hit(0, value)), b"coordinate"),
                    (unit((0, 0, 0, bits(value))), b"width")])
    for text, split_at in (("א", 1), ("a\u0301", 1), ("👩🏽\u200d💻", 8), ("🇯🇵", 4)):
        raw = text.encode()
        n = len(raw)
        for q in (caret(split_at), (2, 0, split_at, 0)):
            bad.append((packet(raw, [line(n, 10)], [atom(n)], [q]), b"boundary"))
        bad.append((packet(raw, [line(n, 20)], [atom(split_at), atom(n)], [caret(0)]),
                    b"grapheme count"))
    for size, atoms, rows, count in ((65537, 0, 1, 1), (1, 2, 1, 1), (0, 0, 0, 1),
                                     (1, 1, 3, 1), (0, 0, 1, 0), (1, 1, 1, 65537)):
        bad.append((words([size, 0, 17, atoms, rows, count]), b"header"))
    for request, reason in bad:
        reject(cmd, request, reason)
    partial = run(cmd, input=base+base[:-1], capture_output=True, timeout=10)
    assert partial.returncode == 2 and partial.stdout == execute(cmd, base)
    return len(bad)+1


def mutations(folder, arch):
    code = (HERE/"rules.kn").read_text() + (HERE/"main.kn").read_text()
    source = folder/"changed.kn"
    for old, new in (("p==rev", "p!=rev"), ("int(b<a)", "int(b>a)"),
                     ("more==1", "more==0"), ("left==0", "left==1")):
        assert code.count(old) == 1
        source.write_text(code.replace(old, new))
        result = run([ROOT/"kern-cross", "--json", "build", source, "--target", arch,
                      "--strict", "--laws", HERE/"rules.laws.kn", "-o", folder/"changed"],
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
        parser.error("stress needs a Rust probe")
    layouts = frozen()
    fresh, extra = {}, {}
    for version, exe in ((17, args.rust17), (18, args.rust18)):
        if exe:
            fresh[version] = verify(exe, layouts)
            if args.stress:
                extra[version] = stress(exe)
            print(version, "fresh Rune hit capture matches", flush=True)
    run([ROOT/"kern-cross", "check", HERE/"measured.kn"], check=True, timeout=30)
    for program in programs(HERE/"rules.kn"):
        program.check("hit", [((0, 1, 0, 1, 0), 1), ((0, 1, 0, 0, 0), 0),
                              ((1, 0, 1, 1, 0), 0), ((2, 3, 3, 0, 1), 1)])
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for arch, runner in TARGETS:
            mutations(folder, arch)
            binary = folder/arch
            run([ROOT/"kern-cross", "build", HERE/"hit.kn", "--io", "--include",
                 HERE.parent, "--target", arch, "-o", binary], check=True, timeout=60)
            cmd = [*runner, binary]
            controls(cmd)
            print(arch, negatives(cmd), "refusals, 4 mutants", flush=True)
            for v in (17, 18):
                a, b, c = replay(cmd, v, CASES, layouts, fresh.get(v))
                print(arch, v, a, "carets,", b, "hits,", c, "selections", flush=True)
                if v in extra:
                    counts = replay(cmd, v, *extra[v], extended=True)
                    print(arch, v, "398 stress layouts,", counts, "and 2 split refusals", flush=True)


if __name__ == "__main__":
    main()
