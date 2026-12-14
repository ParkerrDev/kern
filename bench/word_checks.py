"""Time fresh compiler checks and keep failures separate from verified results."""
import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from statistics import median

CASES = {
    "toggle": ["examples/toggle.kn"],
    "faults": ["examples/vote-bits.kn", "--strict", "--laws", "examples/vote-bits.laws.kn"],
    "majority": ["examples/vote-bits.kn", "--spec", "examples/specs/vote-bits.kn"],
    "selector": ["examples/mask.kn", "--spec", "examples/specs/mask.kn"],
    "control": ["bench/clamp.kn", "--spec", "examples/specs/clamp.kn"],
}
MODES = {"default": [], "local": ["--order", "--no-solver"]}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def files():
    return {path: digest(path) for args in CASES.values() for path in args if path.endswith(".kn")}


def sample(compiler, args):
    cmd = [compiler, "--json", "check", *args]
    start = time.monotonic_ns()
    result = subprocess.run(cmd, timeout=60, capture_output=True, check=False)
    ns = time.monotonic_ns() - start
    event = json.loads(result.stderr)
    if result.stdout:
        raise ValueError("unexpected check output")
    if result.returncode == 0 and event == {"level": "info", "action": "check", "success": True}:
        return [ns, "verified"]
    if result.returncode == 1 and event["level"] == "error":
        return [ns, event["code"]]
    raise ValueError(f"unexpected compiler result {result.returncode}")


def run(baseline, candidate, rounds):
    compilers = {"before": baseline.resolve(), "after": candidate.resolve()}
    ids = {name: digest(path) for name, path in compilers.items()}
    solvers = {digest(path.parent / ".venv/bin/z3") for path in compilers.values()}
    if len(solvers) != 1 or len(set(ids.values())) != 2:
        raise ValueError("expected two distinct compilers with the same solver")
    record = {
        "cpu": sorted(os.sched_getaffinity(0)), "compiler_sha256": ids,
        "solver_sha256": solvers.pop(), "files": files(), "cases": CASES, "modes": MODES,
        "columns": ["wall_ns", "result"], "rounds": [],
    }
    for i in range(rounds):
        block = {}
        for j, (name, args) in enumerate(CASES.items()):
            block[name] = {}
            for mode, flags in MODES.items():
                order = list(compilers)
                if (i+j) % 2:
                    order.reverse()
                block[name][mode] = {key: sample(compilers[key], args + flags) for key in order}
            print(i + 1, name, block[name]["default"], flush=True)
        record["rounds"].append(block)
    if record["files"] != files() or any(digest(compilers[key]) != ids[key] for key in ids):
        raise ValueError("inputs changed during measurement")
    return record


def table(record):
    def cell(samples):
        values = [ns / 1_000_000 for ns, _ in samples]
        verdict = {result for _, result in samples}
        if len(verdict) != 1 or min(values) <= 0:
            raise ValueError("mixed verdicts or invalid measurements")
        return (f"{verdict.pop()} {median(values):,.3f} "
                f"({min(values):,.3f} to {max(values):,.3f})")

    rows = ["| Check | Mode | Before, ms | After, ms |", "| --- | --- | ---: | ---: |"]
    for name in CASES:
        for mode in MODES:
            pairs = [r[name][mode] for r in record["rounds"]]
            old, new = (cell([pair[version] for pair in pairs]) for version in ("before", "after"))
            rows.append(f"| {name} | {mode} | {old} | {new} |")
    return "\n".join(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 100:
        parser.error("choose 1 to 100 rounds")
    data = run(args.before, args.after, args.rounds)
    args.output.write_text(json.dumps(data, indent=2) + "\n")
