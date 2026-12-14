"""Optional differential replay of external IEEE 754 fixtures. No project data is bundled."""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import tempfile

from synthesis.cli import HERE, KERN, run
from synthesis.legacy import packet, real

# Original opcode numbers, independent of the translator's dispatch table.
APPROXIMATE = {"trading": {11, 12}, "classify": {11}, "physics": {7, 8, 14, 15}, "policy": {11, 12}}


def verify(command, block):
    profile = block["profile"]
    counts = Counter()
    worst = 0.0
    for index, case in enumerate(block["cases"]):
        ops = [gene[0] for gene in case["prog"]]
        if profile == "policy":
            ops = [op % 16 for op in ops]
        approx = bool(APPROXIMATE[profile].intersection(ops))
        rows = [[real(value) for value in row] for row in case["x"]]
        data = packet(profile, [case["prog"]], rows)
        actual = run(*command, data=data).split()
        for i, (reply, expected) in enumerate(zip(actual, case["y"], strict=True)):
            x, y = real(int(reply)), real(expected)
            error = abs(x-y) / max(1, abs(y))
            if not math.isfinite(error) or (error >= 1e-3 if approx else x != y):
                raise ValueError(f"{profile} case {index} row {i}, scaled error {error}")
            counts["total"] += 1
            counts["identical"] += int(x == y)
            counts["exact_required"] += int(not approx)
            worst = max(worst, error)
    if not counts["total"]:
        raise ValueError("empty profile")
    print(profile, dict(counts), "maximum scaled error", worst)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vectors", type=Path)
    parser.add_argument("--arm", action="store_true")
    args = parser.parse_args()
    blocks = json.loads(args.vectors.read_bytes())
    if sorted(block["profile"] for block in blocks) != sorted(APPROXIMATE):
        raise ValueError("expected one block per profile")
    with tempfile.TemporaryDirectory() as folder:
        exe = Path(folder)/"legacy"
        compiler = KERN.with_name("kern-cross") if args.arm else KERN
        target = "aarch64" if args.arm else "x86_64"
        run(compiler, "build", HERE/"legacy.kn", "--target", target, "--io", "--opt", "-o", exe)
        for block in blocks:
            verify(["qemu-aarch64-static", exe] if args.arm else [exe], block)


if __name__ == "__main__":
    main()
