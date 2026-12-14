"""Run strict builds on the public sensor corpus and the tight interval endpoints."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.numeric.generate import sensor_inputs
from evaluation.numeric.oracle import sensor


def corpus():
    yield from sensor_inputs()
    for values in permutations((99, 100, 101)):
        for sample in (96, 97, 103, 104):
            yield "boundary", *values, sample
    for values in sorted(set(permutations((100, 100, 2**31-1)))):
        for sample in (99, 100, 101):
            yield "tie", *values, sample


def run(*args):
    return subprocess.run(args, cwd=ROOT, check=True, stdout=subprocess.PIPE, timeout=15).stdout


def check(arch, compiler, prefix, binary):
    build = (ROOT / compiler, "build", "examples/anomaly.kn", "--target", arch, "-o", binary)
    run(*build)
    plain = binary.read_bytes()
    run(*build, "--strict", "--laws", "examples/outlier.laws.kn")
    if binary.read_bytes() != plain:
        raise AssertionError(f"{arch} proof changed the executable")
    counts = Counter()
    for category, *values in corpus():
        expected = sensor(*values)
        output = run(*prefix, binary, *map(str, values))
        if output != f"{expected}\n".encode():
            raise AssertionError((arch, values, output, expected))
        counts[category, expected] += 1
    if counts.total() != 1076:
        raise AssertionError(("unexpected sensor corpus size", counts.total()))
    print(arch, counts.total(), sorted(counts.items()))


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        check("x86_64", "kern", [], Path(tmp)/"native")
        check("aarch64", "kern-cross", ["qemu-aarch64-static"], Path(tmp)/"arm")
