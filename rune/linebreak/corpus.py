"""Optional differential on ICU4X's local test strings and longer mixed sequences."""
from bisect import bisect_right
from hashlib import sha256
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import sys

from rune.harness import TARGETS
from rune.linebreak.cases import capture, classes
from rune.linebreak.test_linebreak import build, flags


def samples(folder):
    points = classes()

    def dictionary(ch):
        return points[bisect_right(points, ord(ch)*64+63)-1]%64 == 46

    for name in ("LineBreakTest_15.1.txt", "LineBreakTest_17.txt"):
        for row in (folder/name).read_text().splitlines():
            fields = row.split("#")[0].split()
            if not fields:
                continue
            text = "".join(chr(int(c,16)) for c in fields[1::2])
            if not any(dictionary(a) and dictionary(b) for a,b in zip(text, text[1:])):
                yield text


def main():
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    folder, *probes = sys.argv[1:]
    texts = list(samples(Path(folder)))
    assert len(texts) == 29602
    rng = Random(48392)
    chars = "\r\n漢漢）」⟩、《⓪#()™aA01# $ €% «»?-,./:  \u200b\u200d\u0301\u0301\ufe0fक्🇦🇨🙌🏻𝄞"
    texts.extend("".join(rng.choices(chars, k=rng.randrange(1,36))) for _ in range(24576))
    digest = "9afb747cd766283c17547592ae98f9b22e45e0b419180af2c212f9e413980ddc"
    for exe in probes:
        assert sha256(capture(exe, texts)).hexdigest() == digest
    with TemporaryDirectory() as tmp:
        for arch, runner in TARGETS:
            actual = flags(build(tmp, arch, runner), texts)
            assert len(actual) == 533027 and sha256(actual).hexdigest() == digest
            print(arch, len(texts), "extended cases,", len(actual), "line flags")


if __name__ == "__main__":
    main()
