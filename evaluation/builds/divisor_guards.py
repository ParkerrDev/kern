"""Local paired build times for changed inputs with and without a divisor guard."""
import argparse
from contextlib import ExitStack
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import select
import shutil
import statistics
import subprocess
import tempfile
import time

from evaluation.conformance.cache import frame


CASES = {
    "quotient": "if d==0 {0} else {N/d}",
    "remainder": "if d==0 {0} else {N%d}",
    "short": "int(d==0 || N/d>1)",
    "positive": "if d>0 {N/d} else {0}",
}
ROUNDS = 30
SEED = 10543
CLOCK = time.monotonic_ns


def run_one(tool, proc, command):
    if proc is None:
        start = CLOCK()
        result = subprocess.run([tool, *command], capture_output=True, check=True, timeout=15)
        elapsed = CLOCK()-start
        if result.stdout or result.stderr:
            raise RuntimeError(result)
        return elapsed, ""
    batch = frame(*command)
    start = CLOCK()
    proc.stdin.write(batch)
    proc.stdin.flush()
    if not select.select([proc.stdout], [], [], 15)[0]:
        raise TimeoutError("missing session response")
    data = proc.stdout.readline()
    elapsed = CLOCK()-start
    reply = json.loads(data)
    if reply["status"] != 0:
        raise RuntimeError(reply)
    return elapsed, reply["queries"]


def check_image(output, case, row):
    n = 10+row
    for d in (-3, 0, 3):
        q = n//3 * (-1 if d < 0 else 1) if d else 0
        expected = {"quotient": q, "remainder": n-d*q if d else 0,
                    "short": int(d == 0 or q > 1), "positive": q if d > 0 else 0}[case]
        if subprocess.check_output([output, str(d)], timeout=5) != f"{expected}\n".encode():
            raise RuntimeError((case, row, d, expected))


def collect(tools, mode, folder):
    rng = random.Random(SEED)
    source, output = folder/"case.kn", folder/"image"
    command = ("build", str(source), "-o", str(output))
    with ExitStack() as stack:
        sessions = {}
        for name, tool in tools.items():
            sessions[name] = None
            if mode == "incremental":
                sessions[name] = stack.enter_context(subprocess.Popen(
                    [tool, "session", "--incremental"], stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        try:
            for case, expression in CASES.items():
                order = [False, True]*(ROUNDS//2)
                rng.shuffle(order)
                # The first pair warms each path. Every request changes
                # the literal, including consecutive edits in one session.
                for row, reverse in enumerate([False, *order]):
                    body = expression.replace("N", str(10+row))
                    source.write_text("fn main(d)="+body)
                    hashes = set()
                    for rank, name in enumerate(reversed(tools) if reverse else tools):
                        output.unlink(missing_ok=True)
                        elapsed, queries = run_one(tools[name], sessions[name], command)
                        digest = sha256(output.read_bytes()).hexdigest()
                        hashes.add(digest)
                        if row:
                            yield mode, case, row, rank, name, elapsed, queries, digest
                    if len(hashes) != 1:
                        raise RuntimeError((case, row, hashes))
                    check_image(output, case, row)
        finally:
            for proc in sessions.values():
                if proc is not None:
                    proc.stdin.close()
                    if proc.wait(timeout=15) or proc.stdout.read() or proc.stderr.read():
                        raise RuntimeError("unexpected session exit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    tools = {"previous": args.previous.resolve(), "current": Path("kern").resolve()}
    if len(os.sched_getaffinity(0)) != 1:
        parser.error("pin this comparison to one available logical CPU with taskset")
    print("cpu", next(iter(os.sched_getaffinity(0))))
    for name, tool in tools.items():
        print(name, sha256(tool.read_bytes()).hexdigest())
    solver = Path(".venv/bin/z3").resolve()
    print("solver", sha256(solver.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(dir="build") as work:
        folder = Path(work).resolve()
        (folder/".venv/bin").mkdir(parents=True)
        shutil.copy2(solver, folder/".venv/bin/z3")
        # Equal-length paths, one solver and one output location for both.
        copies = {name: folder/f"tool{i}" for i, name in enumerate(tools)}
        for name, tool in tools.items():
            shutil.copy2(tool, copies[name])
        rows = [r for mode in ("process", "incremental") for r in collect(copies, mode, folder)]
    with args.csv.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("mode", "case", "round", "order", "tool", "ns", "queries", "sha256"))
        writer.writerows(rows)
    for mode in ("process", "incremental"):
        for case in CASES:
            times = {t: [r[5] for r in rows if r[:2] == (mode, case) and r[4] == t] for t in tools}
            print(mode, case, *(statistics.median(v) for v in times.values()), "ns")


if __name__ == "__main__":
    main()
