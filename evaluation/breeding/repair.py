"""Exploratory second pass. One change of arithmetic semantics per rejected finalist."""

import argparse
import subprocess
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns

from synthesis import data as kn
from synthesis.encoding import fields
from synthesis.instrument import champion

from .study import TRANSFER, save


def wide(program):
    """Remove intermediate saturation on arithmetic nodes, retaining the final operation."""
    lines = program.source().splitlines()
    changed = 0
    for i, token in enumerate(program.tokens[:-1]):
        op, dst, *_ = fields(token)
        if op not in (2, 3, 4, 13):
            continue
        prefix = f"    let r{dst}_{i} = "
        (index,) = [j for j, line in enumerate(lines) if line.startswith(prefix)]
        opening, closing = ("min(", ",1000000);") if op == 13 else ("clamp(", ",-1000000,1000000);")
        expr = lines[index][len(prefix) :]
        kn.require(expr.startswith(opening) and expr.endswith(closing), "unexpected emitter")
        lines[index] = prefix + expr[len(opening) : -len(closing)] + ";"
        changed += 1
    return "\n".join(lines) + "\n", changed


def prove(path, spec, data):
    exe = path.with_suffix(".bin")
    start = perf_counter_ns()
    try:
        result = subprocess.run(
            [kn.KERN, "--json", "build", path, "--order", "--spec", spec, "-o", exe],
            check=False,
            capture_output=True,
            timeout=5,
        )
    except subprocess.TimeoutExpired:
        return -3, perf_counter_ns() - start
    elapsed = perf_counter_ns() - start
    path.with_suffix(".log").write_bytes(result.stderr)
    if result.returncode:
        if b'"E30"' in result.stderr:
            return -4, elapsed
        return (0 if b'"E34"' in result.stderr else -2), elapsed
    for *args, want in data:
        kn.require(kn.run(exe, *map(str, args)) == f"{want}\n".encode(), "proved output mismatch")
    return 1, elapsed


def repair(study, out):
    kn.require((study / "complete.kn").is_file(), "study incomplete")
    out.mkdir()
    records = []
    for name, (width, _, _) in TRANSFER.items():
        source = study / name
        spec = source / "spec.kn"
        data = kn.samples((source / "train.kn").read_bytes()) + kn.samples(
            (source / "test.kn").read_bytes()
        )
        cache = {}
        subset = []
        for run in kn.load((source / "runs.kn").read_bytes())["runs"]:
            if run["proof"] != 0:
                continue
            seed, p = run["seed"], run["policy"]
            _, loss, program = champion((source / f"s{seed}p{p}.txt").read_bytes(), width)
            kn.require(loss == 0 and run["test_misses"] == 0, "inconsistent rejection")
            tag = sha256(program.binary()).hexdigest()
            kn.require((source / (tag + ".kn")).read_text() == program.source(), "changed finalist")
            original = (source / (tag + ".log")).read_bytes()
            kn.require(b'"E34"' in original, "expected counterexample")
            text, changes = wide(program)
            path = out / f"{name}_{tag}.kn"
            fresh = program not in cache
            if fresh:
                if changes:
                    path.write_text(text)
                    cache[program] = prove(path, spec, data)
                else:
                    cache[program] = (-1, 0)
            verdict, ns = cache[program]
            subset.append((run["task"], seed, p, changes, verdict, int(fresh), ns if fresh else 0))
        if subset:
            print(name, len(subset), "rejected,", sum(s[4] == 1 for s in subset), "repaired", flush=True)
            records.extend(subset)
    if records:
        save(
            out / "results.kn",
            kn.chunks("repairs", ("task", "seed", "policy", "edits", "proof", "fresh", "ns"), records),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    repair(args.study, args.output)
