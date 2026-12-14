"""Replay Rune's atlas cache and shelf resize fixtures on both Kern targets."""
import subprocess
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import ROOT, programs

HERE = Path(__file__).resolve().parent
ATLAS = HERE / "atlas.kn"
LOW, HIGH = -(1 << 63), (1 << 63) - 1
HEIGHTS = (64, 128, 256, 512, 1024)


def invalid(base, bounds):
    for i, (low, high) in enumerate(bounds):
        for bad in (LOW, low - 1, high + 1, HIGH):
            if LOW <= bad <= HIGH and not low <= bad <= high:
                yield (*base[:i], bad, *base[i+1:]), -1


def slots():
    # Upstream trim_tests.rs checks offscreen expiry, a draw at frame 300,
    # retention on page 1 and immediate release at rest.
    for page in (0, 1, 2):
        for age, expected in ((599, 1), (600, 0), (600 - 300, 1), (HIGH, 0)):
            yield (0, 0, page, age, 1, 0, 0, 0), expected
        yield (2, 0, page, 300, 1, 0, 0, 0), 0
    for web, limit in enumerate((10, 4)):
        for live, touched, shown, busy in product(range(2), repeat=4):
            flags = live, touched, shown, busy
            for page in (limit-1, limit):
                for age in (599, 600):
                    warm = age == 599 if page < limit else busy
                    yield (0, web, page, age, *flags), int(touched or live and warm)
            yield (1, web, HIGH, HIGH, *flags), int(shown or touched)
            yield (2, web, HIGH, HIGH, *flags), int(shown and live)
    yield from invalid((0, 0, 1, 0, 1, 0, 0, 1), [(0, 2), (0, 1), (0, HIGH), (0, HIGH)] + [(0, 1)]*4)


def fields(inputs, outputs):
    for field, value in enumerate(outputs):
        yield (*inputs, field), value


def pages():
    # Each expected tuple gives page height, SparseOnce and dirty rows.
    for inputs, outputs in (
        ((1, 1024, 18, 0, 0, 0, 0, 0), (64, 0, 64)),
        ((1, 1024, 18, 0, 0, 0, 1, 0), (1024, 0, 0)),
        ((1, 1024, 18, 0, 0, 1, 1, 0), (64, 0, 64)),
        ((1, 1024, 18, 0, 1, 1, 0, 0), (1024, 0, 0)),
        ((1, 256, 0, 1, 1, 0, 0, 0), (256, 1, 0)),
        ((1, 256, 0, 1, 0, 0, 0, 0), (0, 0, 0)),
        ((2, 128, 0, 1, 0, 1, 0, 0), (0, 0, 0)),
        ((0, 128, 64, 1, 0, 1, 0, 0), (128, 1, 0)),
        ((0, 128, 65, 1, 0, 1, 0, 0), (128, 0, 0)),
        ((0, 128, 129, 1, 0, 1, 0, 0), (256, 0, 256)),
    ):
        yield from fields(inputs, outputs)

    for used in (1, 63, 64, 65, 127, 128, 129, 255, 256, 257, 511, 512, 513, 1023, 1024):
        target = next(h for h in HEIGHTS if h >= used)
        for rows in HEIGHTS:
            new = max(rows, target)
            yield from fields((0, rows, used, 0, 0, 1, 0, 0), (new, 0, new if new > rows else 0))
        yield from fields((2, 1024, used, 0, 0, 1, 0, 0), (target, 0, target if target < 1024 else 0))
    base = (1, 256, 100, 0, 0, 1, 0, 0, 0)
    yield from invalid(base, [(0, 3), (64, 1024), (0, 256)] + [(0, 1)]*5 + [(0, 2)])
    for h in (100, 127, 129, 1023):
        yield (1, h, *base[2:]), -1
    yield (0, 64, 0, *base[3:]), -1
    yield (0, 64, 1025, *base[3:]), -1
    yield (3, 64, 1, *base[3:]), -1


def replay(program, rows, events):
    sparse = 0
    for event, used, patch, expected in events:
        args = event, rows, used, sparse, 0, 0, 0, patch
        actual = tuple(program.value(*args, field) for field in range(3))
        if actual != expected:
            raise AssertionError((program.arch, args, expected, actual))
        rows, sparse, _ = actual


def transitions(program):
    replay(program, 512, [
        (1, 160, 0, (512, 1, 0)),
        (1, 160, 0, (256, 0, 256)),
    ])
    replay(program, 256, [
        (1, 100, 0, (256, 1, 0)),
        (1, 100, 1, (256, 1, 0)),
        (1, 100, 0, (128, 0, 128)),
    ])
    replay(program, 256, [
        (1, 96, 0, (256, 1, 0)),
        (0, 150, 0, (256, 0, 0)),
        (1, 96, 0, (256, 1, 0)),
        (1, 96, 0, (128, 0, 128)),
        (1, 64, 0, (128, 1, 0)),
        (3, 0, 0, (128, 0, 0)),
        (1, 64, 0, (128, 1, 0)),
        (1, 96, 0, (128, 0, 0)),
        (1, 16, 0, (128, 1, 0)),
        (1, 16, 0, (64, 0, 64)),
        (1, 16, 0, (64, 0, 0)),
    ])


def reject(main, laws, old, new):
    with TemporaryDirectory() as folder:
        source = Path(folder) / "mutant.kn"
        source.write_bytes(ATLAS.read_bytes().replace(old, new) + main)
        result = subprocess.run(
            [ROOT / "kern-cross", "check", source, "--strict", "--laws", laws],
            check=False, capture_output=True, timeout=15,
        )
        if result.returncode != 1 or b"E34" not in result.stderr:
            raise AssertionError((old, new, result.stderr))


def test_atlas():
    for name, args, cases, changes in (
        ("slot", "e,w,p,a,l,t,s,b", list(slots()), [
            (b"age < 600", b"age <= 600"),
            (b"page < limit", b"page <= limit"),
        ]),
        ("page", "e,h,u,s,d,c,l,p,f", list(pages()), [
            (b"4 * target", b"2 * target"),
            (b"lost == 0 && patch == 0", b"lost == 0 || patch == 0"),
            (b"2 * used > rows", b"2 * used >= rows"),
        ]),
    ):
        main = f"fn main({args}) = atlas_{name}({args})\n".encode()
        laws = HERE / f"{name}.laws.kn"
        for program in programs(ATLAS, laws=laws, main=main):
            program.check(name, cases)
            if name == "page":
                transitions(program)
            print(f"{program.arch} atlas {name} passed {len(cases)} field checks")
        for old, new in changes:
            reject(main, laws, old, new)


if __name__ == "__main__":
    test_atlas()
