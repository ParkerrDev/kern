"""Exact mixed Latin accent layout, hits, selections and keyboard movement."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from string import ascii_letters
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

from rune.harness import ROOT, TARGETS, programs
from rune.rtl_nav import cases as nav
from rune.rtl_nav.accents import MARKS, batches, inventory
from rune.rtl_nav.test_hard import commands
from rune.rtl_wrap import cases as wrap
from rune.rtl_wrap.accents import table
from rune.rtl_wrap.test_wrap import build, rules

LAYOUTS = "5df107ac086dbefcff3cdaba1a4d351b46d882928cfbca6c3b3e4ccddf7873c1"
ANSWERS = "e36cf205b2de99e93dee192e53883d3187654d552c4fefbc4b1986eb68cac703"
KEYS = {
    17: "6a98ee89f97082d507ac4911bd232664c22a7b35d8e08fc26e7de97c440934a6",
    18: "fcc423e1384f51f8960d92d0c50cc2e367c858770ea38322c4db042ad924014a",
}


def laws(tmp):
    assert (wrap.HERE/"layout.kn").read_text().endswith("\n".join(table())+"\n")
    src = tmp/"accent.kn"
    src.write_text(rules())
    entry = (wrap.HERE/"main.kn").read_bytes()
    spec = wrap.HERE/"rules.laws.kn"
    for p in programs(src, laws=spec, main=entry):
        p.check("accent", [((9, 13, 0, 0, 0, 0, 0), 4), ((10, 247, 0, 0, 0, 0, 0), 0)])
        for old, new in (("<=383", "<383"), ("c!=215", "c!=216"), ("<=122", "<122"),
                         ("12<=flags", "13<=flags"), ("c==8233", "c==8234")):
            assert rules().count(old) == 1
            mutant = tmp/"mutant.kn"
            mutant.write_bytes(rules().replace(old, new).encode()+entry)
            result = run([ROOT/"kern-cross", "--json", "build", mutant, "--target", p.arch,
                          "--strict", "--laws", spec, "-o", tmp/"bad"],
                         capture_output=True, timeout=30)
            assert result.returncode and b"E34" in result.stdout+result.stderr, (old, result)


def mutations(folder, arch, runner, layout):
    cases = [("ب e\u0301 x\u0301", 0, 72, 16, 13)]
    expected, _ = wrap.replay(layout, cases, 18)
    driver = (wrap.HERE/"wrap.kn").read_text()
    code = (wrap.HERE/"runs.kn").read_text()
    for old, new in (("rt_base[i] = glyph", "rt_base[i] = rt_base[i]"),
                     ("f32(rt_x)*scale", "f32(rt_x+1)*scale")):
        assert code.count(old) == 1
        src = folder/"altered.kn"
        src.write_text(driver.replace('  include "rtl_wrap/runs.kn"', code.replace(old, new)))
        altered = [*runner, build(arch, folder, src)]
        records, _ = wrap.replay(altered, cases, 18)
        assert records != expected and records[0][:16] == expected[0][:16], old


def controls(motion, layout):
    good = ("ب e\u0301\r\nx\u0301", 0, 70, 16, 13)
    bad = [(1, "ب café", 5), (3, "ب e\u0301", 5), (3, "ب\r\né", 9), (5, "", 8),
           (2, "ب ŉ", 13), (3, "ب j\u0338", 13), (3, "ب e\u0301\u0300", 13),
           (3, "ب 1\u0300", 13), (3, "ب x\u0338", 13), (1, "ب\tü", 13),
           (1, "ب ב é", 13), (3, "ب à\u0308", 13), (4, "é"*513, 13)]
    cases = [good]+[(s, 0, 70, 16, flag) for _, s, flag in bad]+[good]
    rows, _ = wrap.replay(layout, cases, 18)
    assert rows[0] == rows[-1] and rows[1:-1] == [wrap.words(code, 0, 0, 0) for code, *_ in bad]
    step = (0, 0, 0, nav.FREE, ((5, 0), (0, 1)))
    out = nav.execute(motion, nav.request([(c, [step]) for c in cases], 18))
    expected = nav.execute(motion, nav.request([(good, [step])], 18))
    assert out == expected+b"".join(rows[1:-1])+expected
    stops = set(nav.stops(good[0]))
    assert stops == {0, 2, 3, 6, 8, 11}
    prefix = nav.request([], 18)
    count = 0
    for at in sorted(set(range(12))-stops):
        for cmd, pkt in [(layout, wrap.packet(good, 18, [wrap.caret(at)])),
                         (layout, wrap.packet(good, 18, [(2, 0, at, 0)])),
                         (motion, nav.packet(good, [(at, *step[1:])], 18)),
                         (motion, nav.packet(good, [(0, at, *step[2:])], 18))]:
            result = run(cmd, input=prefix+pkt, capture_output=True, timeout=20)
            assert result.returncode == 2 and b"boundary" in result.stderr and result.stdout == rows[0]
            count += 1
    return len(bad), count


def compare(targets, version, probes):
    layouts, answers, keys = sha256(), sha256(), sha256()
    cases = list(inventory())
    records = wrap.capture(probes[0], cases) if probes else None
    for _, layout in targets:
        actual, _ = wrap.replay(layout, cases, version)
        if records is None:
            records = actual
        assert actual == records
    layouts.update(b"".join(records))
    totals = Counter()
    for batch in batches():
        fields = [case for case, _ in batch]
        if probes:
            records = wrap.capture(probes[0], fields)
        else:
            records, _ = wrap.replay(targets[0][1], fields, version)
        actions = [list(wrap.inputs(row)) for row in records]
        expected = (wrap.rust(probes[0], fields, actions), nav.capture(probes[1], batch)) if probes else None
        for motion, layout in targets:
            actual, replies = wrap.replay(layout, fields, version, actions)
            assert actual == records, (version, fields[0], "layout")
            output = nav.replay(motion, batch, version)
            if expected is None:
                expected = replies, output
            assert replies == expected[0] and output == expected[1], (version, fields[0])
        layouts.update(b"".join(records))
        answers.update(expected[0])
        keys.update(expected[1])
        totals.update(q[0] for group in actions for q in group)
        totals["fields"] += len(fields)
        totals["rows"] += sum(unpack_from("<I", r, 4)[0] for r in records)
        totals["keys"] += sum(nav.steps(rows) for _, rows in batch)
    for digest, frozen in ((layouts, LAYOUTS), (answers, ANSWERS), (keys, KEYS[version])):
        assert digest.hexdigest() == frozen, (version, digest.hexdigest())
    print(version, "live" if probes else "frozen", len(cases), "inventory,", totals["fields"],
          "fields,", totals["rows"], "rows,", totals[0], "carets,", totals[1], "hits,",
          totals[2], "selections,", totals["keys"], "keys", flush=True)


def pairs(targets, version, probe):
    cases = [("ب "+s+c, 0, 100, 16, 13) for s in MARKS for c in ascii_letters]
    cases += [("ب "+c+s, 1, 100, 17, 13) for s in MARKS for c in ascii_letters]
    cases += [("ب "+s+c, 2, 30, 17, 13) for s in MARKS for c in ".,;!?-_:/()"]
    for start in range(0, len(cases), 2000):
        group = cases[start:start+2000]
        records = wrap.capture(probe, group)
        for _, layout in targets:
            actual, _ = wrap.replay(layout, group, version)
            for case, got, expected in zip(group, actual, records, strict=True):
                assert got == expected, (version, case)
    print(version, len(cases), "accent pairs on both targets", flush=True)


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    for version in KEYS:
        parser.add_argument(f"--rust{version}", type=Path, nargs=2, metavar=("HIT", "VISUAL"))
    parser.add_argument("--pairs", action="store_true")
    args = parser.parse_args()
    if args.pairs and not (args.rust17 or args.rust18):
        parser.error("--pairs requires at least one Rust probe pair")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        laws(folder)
        targets = []
        for arch, runner in TARGETS:
            motion, layout = commands(folder, arch, runner)
            targets.append((motion, layout))
            mutations(folder, arch, runner, layout)
            print(arch, "7 mutants, fallbacks and boundary refusals", *controls(motion, layout), flush=True)
        for version in KEYS:
            probes = getattr(args, f"rust{version}")
            compare(targets, version, probes)
            if args.pairs and probes:
                pairs(targets, version, probes[0])


if __name__ == "__main__":
    main()
