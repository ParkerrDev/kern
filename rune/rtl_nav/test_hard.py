"""Check native paragraph breaks and keyboard motion across Linux targets."""
from hashlib import sha256
from pathlib import Path
import re
from struct import unpack_from
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.rtl_nav.cases import HERE, batches, replay, steps
from rune.rtl_wrap.cases import replay as layout
from rune.rtl_wrap.test_wrap import build


# These are Kern regression fixtures. The Rune probe lacks the hard break flag.
FROZEN = {
    17: "0bf619d2c339ba3039060f7b213f2562442756743b3caabb8375634c3bfd4ec4",
    18: "59ff17823ca42dd90977721135c029d41cf62d3375aa400f32e35d37e68328db",
}


def commands(directory, arch, runner):
    target = directory / arch
    target.mkdir()
    return ([*runner, build(arch, target, HERE / "nav.kn")],
            [*runner, build(arch, target, HERE.parent / "rtl_wrap/wrap.kn")])


def compare(programs, version):
    digest = sha256()
    count = transitions = 0
    for stress in (False, True):
        for batch in batches(stress, hard=True):
            cases = [case for case, _ in batch]
            reference = None
            for nav, wrap in programs:
                output = replay(nav, batch, version)
                records, _ = layout(wrap, cases, version)
                if reference is not None:
                    assert (records, output) == reference, (version, count)
                    continue
                reference = records, output
                digest.update(output)
                for case, record in zip(cases, records, strict=True):
                    status, lines = unpack_from("<II", record)
                    paragraphs = re.split(r"\r\n|[\r\n\u2028\u2029]", case[0])
                    assert status == 0 and lines >= len(paragraphs), (case, status, lines)
            count += len(cases)
            transitions += sum(steps(rows) for _, rows in batch)
    assert digest.hexdigest() == FROZEN[version], (version, digest.hexdigest())
    print(version, count, "layouts,", transitions, "key transitions")


def main():
    if not __debug__:
        raise SystemExit("checks require assertions")
    with TemporaryDirectory() as directory:
        programs = [commands(Path(directory), arch, runner) for arch, runner in TARGETS]
        for version in FROZEN:
            compare(programs, version)


if __name__ == "__main__":
    main()
