"""Check exact visual output, malformed input and counterexamples on both CPUs."""
import argparse
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.bidi_hit.cases import px
from rune.bidi_hit.test_hit import caret, hit, line, packet
from rune.font.fixture import bank
from rune.harness import ROOT, TARGETS, programs
from rune.rtl.capture import HERE, capture, execute, fonts, replay, request, words
from rune.rtl.cases import FALLBACK, SAMPLES, groups, mirrors
from rune.rtl.generate import generate


def mutations(folder, arch):
    code = (HERE/"rules.kn").read_text() + (HERE/"main.kn").read_text()
    source = folder/"changed.kn"
    for old, new in (("2<=left", "3<=left"), ("2*rt_link", "1*rt_link"),
                     ("control==8204", "control==8203"), ("odd==1", "odd==0")):
        assert code.count(old) == 1
        source.write_text(code.replace(old, new))
        result = run([ROOT/"kern-cross", "--json", "build", source, "--target", arch,
                      "--strict", "--laws", HERE/"rules.laws.kn", "-o", folder/"changed"],
                     capture_output=True, timeout=30)
        assert result.returncode and b"E34" in result.stdout+result.stderr, (old, result)


def scalar_targets(folder, arch, runner):
    # Exercise the entire search table regardless of installed glyph coverage.
    source = folder/"lookup.kn"
    source.write_text('''include "rtl/data.kn"
layout Symbol { value:i32 }
task {
  buf value: Symbol[1];
  include "rtl/mirror.kn"
  proc main() {
    var i = 0;
    while i < 2048 {
      let n = read(0,value,0,4);
      if n == 0 { return 0; }
      if n != 4 { fail("short test scalar"); }
      value[0].value = rt_target(value[0].value);
      write(1,value,0,4);
      i = i+1;
    }
    return 0;
  }
}
''')
    table = dict(mirrors())
    keys = sorted({c+d for c in table for d in (-1, 0, 1)})
    expected = [table.get(c, 0) if c not in table or table[c] else -1 for c in keys]
    result = execute(build(folder, arch, runner, source), words(*keys))
    assert [x for x, in iter_unpack("<i", result)] == expected


def glyph_mutations(folder, arch, runner, cmd):
    # These corrupt the actual task, outside the pure law boundary.
    cases = [("بَ", 2, 16), ("بت", 2, 16)]
    clean = replay(cmd, cases, 17)
    for file, old, new, index in (("glyph", "rt_y+font_i16", "rt_y+1+font_i16", 0),
                                  ("components", "rt_apply(form,gid)", "rt_apply(0,gid)", 1)):
        part = (HERE/f"{file}.kn").read_text()
        assert part.count(old) == 1
        source = folder/"mutant.kn"
        driver = (HERE/"rtl.kn").read_text().replace(
            '  include "rtl/shape.kn"', (HERE/"shape.kn").read_text())
        source.write_text(driver.replace(
            f'  include "rtl/{file}.kn"', part.replace(old, new)))
        changed = replay(build(folder, arch, runner, source), cases, 17)
        assert changed[index][:4] == words(0) and changed[index] != clean[index]


def negatives(cmd):
    faces = fonts()
    prefix = bank(faces)
    good = request(("ب", 0, 16), 17)
    broken = bytearray(faces[0])
    index = broken.index(b"GSUB", 12, 512)
    pointer = unpack_from(">I", broken, index+8)[0]
    broken[pointer+4:pointer+6] = bytes(2)
    bad = [(b"", b"size"), (words(1), b"faces"), (words(2, 8388609), b"size"),
           (prefix[:-1], b"data"), (bank([broken, faces[1]]), b"offset"),
           (prefix+good[:11], b"header"), (prefix+good[:-1], b"text"),
           (prefix+good[:-1]+b"x", b"utf8")]
    for size, mode, version, px in [(0, 0, 17, 16), (4097, 0, 17, 16),
                                    (2, 3, 17, 16), (2, 0, 16, 16),
                                    (2, 0, 17, 0), (2, 0, 17, 1025)]:
        bad.append((prefix+words(size, mode, version, px)+good[16:], b"invalid"))
    for data, reason in bad:
        result = run(cmd, input=data, capture_output=True, timeout=15)
        assert result.returncode == 2 and not result.stdout and reason in result.stderr, (
            len(data), reason, result.returncode, result.stderr)
    partial = run(cmd, input=prefix+good+good[:-1], capture_output=True, timeout=15)
    assert partial.returncode == 2 and partial.stdout == execute(cmd, prefix+good)
    return len(bad)+1


# Frozen digests are of Rust records, including negative zero offsets.
FROZEN = {
    "base": "39e9cc8729657e03f779bf927bfa35f7c127c198b1c28171dceeb0b1841dd363",
    "pairs": "0a05a770494dfa46859a8f4fa1e4812c0af14fbbf49c7865b01493acea2914b7",
    "marks": "b8d7869f4eee7444ae8f6aed59d3e699651ca0e7886b2087dd39a71e01f70a7b",
    "controls": "30e5b1980a1076c733fe27cba399a6bbf98d7dbdc55bfe84edc4147992e6c1fc",
    "edges": "fd179e179f97c793d7b258a7528caa525d2fc5d976eac86dbd3398eb2f936947",
    "layout": "7203b2601c283487f34f1cd7c781ca310d0d4252ba8d641a4111b7ed4f308fa1",
    "mirrors": "a2892aed35f5e1192750925ddbb6a68b61f7a97c6cf231eb73c219178528b4ab",
}
# The two test faces cover both directions for ten mirror pairs.
MIRRORS_OK = "4b7dab059ae2a1a2e0eac054403e2888989746f816315a4ab3b784e6f2d19c3d"
BOTH = "()<>[]{}«»‹›⁅⁆⁽⁾₍₎≤≥"
EVEN = "∂∑√∫≈≠⊘⟯"


def supported(name, case):
    c, mode, _ = case
    return name != "mirrors" or c in BOTH or (mode == 1 and c in EVEN)


def check(cmd, version, name, cases, reference):
    rows = replay(cmd, cases, version)
    accepted = []
    for i, (case, result) in enumerate(zip(cases, rows, strict=True)):
        if not supported(name, case):
            assert result == words(2, 0, 0), case
            continue
        assert result[:4] == words(0), (case, result[:12])
        if reference is not None:
            assert result == reference[i], (case, result.hex()[:400], reference[i].hex()[:400])
        accepted.append(result)
    if name in FROZEN:
        digest = MIRRORS_OK if name == "mirrors" else FROZEN[name]
        assert sha256(b"".join(accepted)).hexdigest() == digest, name
    return len(accepted)


def integration(cmd, hits, v):
    # Restore logical order for bidi_hit. Every caret and visual step
    # must land on a byte boundary from the original grapheme list.
    cases = [(text, 0, 16) for text in SAMPLES]
    count = 0
    for (text, mode, _), result in zip(cases, replay(cmd, cases, v), strict=True):
        raw = text.encode()
        n = unpack_from("<I", result, 4)[0]
        clusters = sorted(iter_unpack("<6I", result[12:12+24*n]))
        atoms = [(end, width) for _, end, _, _, width, _ in clusters]
        stops = [0, *(end for end, _ in atoms)]
        assert stops[-1] == len(raw) and stops[:-1] == [cl[0] for cl in clusters]
        width = sum(px(w) for _, w in atoms)
        actions = [caret(at) for at in stops]+[hit(width*i/10) for i in range(11)]
        data = packet(raw, [line(len(raw), width)], atoms, actions, mode, v)
        rows = list(iter_unpack("<12i", execute(hits, data)))
        assert len(rows) == len(actions)
        for row in rows:
            assert row[0] in stops and all(row[i] == -1 or row[i] in stops for i in (8, 10))
        count += len(rows)
    return count


def controls(cmd):
    cases = [(s, 2, 16) for strings in FALLBACK.values() for s in strings]
    expected = [words(k, 0, 0) for k, strings in FALLBACK.items() for _ in strings]
    assert replay(cmd, cases, 17) == expected
    faces = fonts()
    # A missing layout table must never yield a nominal unjoined run.
    for tag in (b"GSUB", b"GPOS"):
        broken = faces[0].replace(tag, b"NONE", 1)
        assert replay(cmd, [("بب", 0, 16)], 17, [broken, faces[1]]) == [words(4, 0, 0)]
    for text in ("ب"*2048, "1"*4096):
        row, = replay(cmd, [(text, 0, 16)], 17)
        assert unpack_from("<II", row) == (0, len(text))


def build(folder, arch, runner, path):
    binary = folder/(path.stem+arch)
    run([ROOT/"kern-cross", "build", path, "--io", "--include", HERE.parent,
         "--target", arch, "-o", binary], check=True, timeout=60)
    return [*runner, binary]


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
    probes = {17: args.rust17, 18: args.rust18}
    for v, exe in probes.items():
        if exe:
            assert generate(exe, v) == (HERE/"data.kn").read_text()
    for program in programs(HERE/"rules.kn"):
        program.check("rtl", [((0, 3, 3, 1), 3), ((1, 2, 8204, 0), 0), ((2, 40, 41, 1), 41)])
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        commands = {}
        for arch, runner in TARGETS:
            mutations(folder, arch)
            cmd = build(folder, arch, runner, HERE/"rtl.kn")
            commands[arch] = cmd
            hits = build(folder, arch, runner, HERE.parent/"bidi_hit/hit.kn")
            controls(cmd)
            scalar_targets(folder, arch, runner)
            glyph_mutations(folder, arch, runner, cmd)
            queries = [integration(cmd, hits, v) for v in probes]
            print(arch, negatives(cmd), "refusals, 6 mutants, caret and hit queries", queries, flush=True)
        for name, cases in groups(args.stress):
            for v, exe in probes.items():
                if not exe and name not in FROZEN:
                    continue
                rows = capture(exe, cases) if exe else None
                if rows and name in FROZEN:
                    assert sha256(b"".join(rows)).hexdigest() == FROZEN[name], (name, v)
                for arch, cmd in commands.items():
                    count = check(cmd, v, name, cases, rows)
                    print(arch, v, name, count, "exact,", len(cases)-count, "fallback", flush=True)


if __name__ == "__main__":
    main()
