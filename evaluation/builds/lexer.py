"""Compare fresh native builds on one pinned Linux CPU with perf stat."""
import argparse
import csv
from hashlib import sha256
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

CASES = {
    "lgrep": ["--workers", "--no-solver"], "lfind": ["--workers", "--no-solver"],
    "lfetch": ["--net"], "lfields": ["--opt", "--no-solver"],
    "ljson": ["--opt", "--no-solver"], "lls": ["--no-solver"],
}


def measure(compiler, name, output):
    build = [compiler, "build", f"utilities/{name}.kn", "--io", *CASES[name], "-o", output]
    # Time a separate launch to exclude perf setup and reporting.
    output.unlink(missing_ok=True)
    start = time.perf_counter_ns()
    subprocess.run(build, check=True, capture_output=True, timeout=30)
    duration = time.perf_counter_ns() - start
    artifact = output.read_bytes()
    command = ["perf", "stat", "-x,", "-e", "instructions:u,cycles:u", "--", *build]
    output.unlink(missing_ok=True)
    run = subprocess.run(command, capture_output=True, text=True, timeout=30,
                         env=dict(os.environ, LC_ALL="C"))
    if run.returncode:
        raise RuntimeError(run.stderr)
    counts = {}
    for row in csv.reader(run.stderr.splitlines()):
        if len(row) < 5 or not row[0].isdigit():
            continue
        # Hybrid PMUs report one unused counter set on the other core type.
        event = row[2].split("/")[-2] if "/" in row[2] else row[2].split(":")[0]
        if event in counts or float(row[4]) != 100:
            raise ValueError(row)
        counts[event] = int(row[0])
    if output.read_bytes() != artifact:
        raise ValueError(f"timed and counted builds differ for {name}")
    return counts["instructions"], counts["cycles"], duration, sha256(artifact).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()
    if len(os.sched_getaffinity(0)) != 1:
        parser.error("pin to one CPU with taskset")
    rng = random.Random(473043)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("round", "case", "first", "version", "instructions", "cycles",
                     "duration_ns", "output_sha256"))
    with tempfile.TemporaryDirectory(dir="build") as directory:
        output = Path(directory) / "program"
        for index in range(-1, 31):
            for name in rng.sample(list(CASES), len(CASES)):
                order = rng.sample(["before", "after"], 2)
                rows = [measure(getattr(args, tag), name, output) for tag in order]
                if rows[0][-1] != rows[1][-1]:
                    raise ValueError(f"output mismatch for {name} in round {index}")
                if index > 0:
                    for tag, row in zip(order, rows):
                        writer.writerow((index, name, order[0], tag, *row))


if __name__ == "__main__":
    main()
