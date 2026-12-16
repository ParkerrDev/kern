"""Paired, unscored build times for guarded integer differences."""
import argparse
from contextlib import ExitStack
import csv
from hashlib import sha256
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import tempfile

from evaluation.builds.divisor_guards import run_one


PREFIX = "fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
CASES = {
    "distinct": PREFIX + "if a!=b {N/(a-b)} else {0}}",
    "ordered": PREFIX + "if a<b {N%(b-a)} else {0}}",
    "literal": "fn main(x)={let a=clamp(x,-100,100); if a!=7 {N/(a-7)} else {0}}",
    "control": "fn main(x)={let a=clamp(x,-100,100); if a!=0 {N/a} else {0}}",
}
ROUNDS = 30
SEED = 91497
HEADER = "mode case round order tool ns queries sha256".split()


def check_image(image, case, n):
    def quotient(d):
        return n//abs(d) * (-1 if d < 0 else 1) if d else 0
    for a, b in ((-3, 0), (0, 3), (7, 7), (9, 4)):
        if case == "ordered":
            expected = n % (b-a) if a < b else 0
        else:
            expected = quotient(a-{"distinct": b, "literal": 7, "control": 0}[case])
        args = [a, b] if case in ("distinct", "ordered") else [a]
        actual = subprocess.check_output([image, *map(str, args)], timeout=5)
        if actual != f"{expected}\n".encode():
            raise ValueError((case, n, args, actual))


def schedule():
    rng = random.Random(SEED)
    for case in CASES:
        order = [False, True]*(ROUNDS//2)
        rng.shuffle(order)
        for i, reverse in enumerate([False, *order]):
            tools = ("previous", "current")
            yield case, i, tools[::-1] if reverse else tools


def collect(folder, mode, tools):
    source, output = folder/"case.kn", folder/"image"
    command = ("build", str(source), "-o", str(output))
    with ExitStack() as stack:
        sessions = {}
        if mode == "incremental":
            for name, tool in tools.items():
                sessions[name] = stack.enter_context(subprocess.Popen(
                    [tool, "session", "--incremental"], stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE))
        try:
            for case, i, order in schedule():
                source.write_text(CASES[case].replace("N", str(10+i)))
                hashes = set()
                for rank, name in enumerate(order):
                    output.unlink(missing_ok=True)
                    elapsed, queries = run_one(tools[name], sessions.get(name), command)
                    digest = sha256(output.read_bytes()).hexdigest()
                    hashes.add(digest)
                    if i:
                        yield mode, case, i, rank, name, elapsed, queries, digest
                if len(hashes) != 1:
                    raise ValueError((case, i, hashes))
                check_image(output, case, 10+i)
        finally:
            for proc in sessions.values():
                proc.stdin.close()
                if proc.wait(timeout=15) or proc.stdout.read() or proc.stderr.read():
                    raise RuntimeError("unexpected session exit")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    if len(os.sched_getaffinity(0)) != 1:
        parser.error("pin to one logical CPU")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        folder = Path(tmp).resolve()
        (folder/".venv/bin").mkdir(parents=True)
        solver = Path(".venv/bin/z3").resolve()
        shutil.copy2(solver, folder/".venv/bin/z3")
        tools = {"previous": folder/"tool0", "current": folder/"tool1"}
        shutil.copy2(args.previous, tools["previous"])
        shutil.copy2("kern", tools["current"])
        for name, path in [*tools.items(), ("solver", solver)]:
            print(name, sha256(path.read_bytes()).hexdigest())
        rows = [r for mode in ("process", "incremental") for r in collect(folder, mode, tools)]
    with args.csv.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    for mode in ("process", "incremental"):
        for case in CASES:
            a, b = [[r[5] for r in rows if r[:2] == (mode, case) and r[4] == t] for t in tools]
            print(mode, case, statistics.median(a), statistics.median(b),
                  sum(x > y for x, y in zip(a, b)))


if __name__ == "__main__":
    main()
