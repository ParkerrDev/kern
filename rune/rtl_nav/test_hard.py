"""Compare hard breaks, hit geometry and keyboard motion with two Rune revisions."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
from struct import unpack_from
from tempfile import TemporaryDirectory

from forms import source
from rune.harness import TARGETS
from rune.rtl_nav import cases as nav
from rune.rtl_wrap import cases as wrap
from rune.rtl_wrap.test_wrap import build


# Captured from Rune with the original UTF-8. The two editors differ on soft End.
LAYOUTS = "02959d10b3818071a545665d1c69aaf2841a4f4a491e669774089a23ffc09c6a"
ANSWERS = "9a30567b7ec14995c390282dcfe4ab15f1306751a36025ed8ef3d0f9b0bbcfa3"
FROZEN = {
    17: "dc22bb563dfeb3b0e176822d8b17dfc18e93e304ede6631905642284e7d7e7b8",
    18: "ae747335f6441948ded3e09f5daeac2784f67e7b1f9c0b7b7bd9982fd76e1eda",
}


def commands(directory, arch, runner):
    target = directory / arch
    target.mkdir()
    return ([*runner, build(arch, target, nav.HERE / "nav.kn")],
            [*runner, build(arch, target, wrap.HERE / "wrap.kn")])


def check_layouts(cases, records):
    for case, record in zip(cases, records, strict=True):
        status, lines = unpack_from("<II", record)
        paragraphs = re.split(r"\r\n|[\r\n\u2028\u2029]", case[0])
        assert status == 0 and lines >= len(paragraphs), (case, status, lines)


def compare(programs, version, probes):
    layouts, answers, keys = sha256(), sha256(), sha256()
    count = rows_seen = traces = transitions = 0
    totals = Counter()
    for stress in (False, True):
        for batch in nav.batches(stress, hard=True):
            cases = [case for case, _ in batch]
            if probes:
                records = wrap.capture(probes[0], cases)
            else:
                records, _ = wrap.replay(programs[0][1], cases, version)
            check_layouts(cases, records)
            actions = [list(wrap.inputs(row)) for row in records]
            totals.update(q[0] for group in actions for q in group)
            expected = None
            if probes:
                expected = wrap.rust(probes[0], cases, actions), nav.capture(probes[1], batch)
            for motion, layout in programs:
                actual, replies = wrap.replay(layout, cases, version, actions)
                output = nav.replay(motion, batch, version)
                assert actual == records, (version, count, "layout")
                if expected is None:
                    expected = replies, output
                assert replies == expected[0], (version, count, "geometry")
                assert output == expected[1], (version, count, "motion")
            layouts.update(b"".join(records))
            answers.update(expected[0])
            keys.update(expected[1])
            count += len(cases)
            rows_seen += sum(unpack_from("<I", record, 4)[0] for record in records)
            traces += sum(len(rows) for _, rows in batch)
            transitions += sum(nav.steps(rows) for _, rows in batch)
    for digest, frozen in ((layouts, LAYOUTS), (answers, ANSWERS), (keys, FROZEN[version])):
        assert digest.hexdigest() == frozen, (version, digest.hexdigest())
    tables, _ = source.read(nav.HERE / "paragraphs.kn")
    actual_counts = (version, count, rows_seen, totals[0], totals[1], totals[2], traces, transitions)
    assert actual_counts in tables["paragraphs"].value.rows, actual_counts
    print(version, "live" if probes else "frozen", count, "layouts,", totals[0], "carets,",
          totals[1], "hits,", totals[2], "selections,", transitions, "key transitions", flush=True)


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    for version in FROZEN:
        parser.add_argument(f"--rust{version}", type=Path, nargs=2, metavar=("HIT", "VISUAL"))
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        programs = [commands(Path(directory), arch, runner) for arch, runner in TARGETS]
        for version in FROZEN:
            compare(programs, version, getattr(args, f"rust{version}"))


if __name__ == "__main__":
    main()
