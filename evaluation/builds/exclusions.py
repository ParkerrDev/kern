"""Measure unscored builds with translated and equality-derived divisor facts."""
import argparse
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

PREFIX = ("fn main(x,y,z)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
          "let c=clamp(z,-100,100); ")
CASES = {
    "identity": ("a!=c", "a-c-0", lambda a, b, c: a-c),
    "subtract": ("a!=1", "a-1", lambda a, b, c: a-1),
    "offset": ("a!=1", "a+(-1)", lambda a, b, c: a-1),
    "equality": ("a==b && b!=c", "a-c", lambda a, b, c: a-c if a == b else 0),
    "control": ("a!=c", "a-c", lambda a, b, c: a-c),
}
HEADER = "mode case round order tool ns queries sha256".split()
ROUNDS = 30


def schedule():
    rng = random.Random(9490)
    for mode in ("process", "incremental"):
        for case in CASES:
            order = [False, True]*(ROUNDS//2)
            rng.shuffle(order)
            for i, reverse in enumerate([False, *order]):
                yield mode, case, i, ("new", "old") if reverse else ("old", "new")


def check(image, divisor, n):
    for args in ((-2, -2, 1), (3, 3, 0), (1, 1, 1), (1, 0, 3), (0, 1, -2)):
        a, b, c = args
        d = divisor(*args)
        expected = n//abs(d)*(-1 if d < 0 else 1) if d else b+c
        result = subprocess.check_output([image, *map(str, args)], timeout=5)
        if result != f"{expected}\n".encode():
            raise ValueError((args, expected, result))


def collect(folder, tools):
    src, out = folder/"case.kn", folder/"image"
    sessions = {}
    try:
        for mode, case, i, order in schedule():
            if mode == "incremental" and not sessions:
                for name, tool in tools.items():
                    sessions[name] = subprocess.Popen([tool, "session", "--incremental"],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            guard, expr, divisor = CASES[case]
            n = 10+i
            src.write_text(PREFIX + f"if {guard} {{{n}/({expr})}} else {{b+c}}}}")
            pair = []
            for rank, name in enumerate(order):
                out.unlink(missing_ok=True)
                command = ("build", str(src), "-o", str(out))
                ns, queries = run_one(tools[name], sessions.get(name), command)
                pair.append((mode, case, i, rank, name, ns, queries, sha256(out.read_bytes()).hexdigest()))
            if pair[0][-1] != pair[1][-1]:
                raise ValueError(pair)
            check(out, divisor, n)
            if i:
                yield from pair
    finally:
        for proc in sessions.values():
            proc.stdin.close()
            if proc.wait(timeout=15) or proc.stdout.read() or proc.stderr.read():
                raise RuntimeError("unexpected session exit")


def summarize(rows):
    for mode, case, i, order in schedule():
        if not i:
            times = {"old": [], "new": []}
            continue
        images = set()
        for rank, name in enumerate(order):
            row = next(rows, None)
            if not row or row[:5] != [mode, case, str(i), str(rank), name]:
                raise ValueError("missing or reordered sample")
            ns, queries, digest = row[5:]
            count = 2 if name == "old" and case not in ("control", "subtract") else 0
            if int(ns) <= 0 or queries != (str(count) if mode == "incremental" else ""):
                raise ValueError(row)
            images.add(bytes.fromhex(digest))
            times[name].append(int(ns))
        if len(images) != 1 or len(images.pop()) != 32:
            raise ValueError("image mismatch")
        if i == ROUNDS:
            old, new = times["old"], times["new"]
            yield mode, case, statistics.median(old), statistics.median(new), sum(
                a > b for a, b in zip(old, new))
    if next(rows, None) is not None:
        raise ValueError("unexpected sample")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    if len(os.sched_getaffinity(0)) != 1:
        parser.error("pin to one logical CPU")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        folder = Path(tmp).resolve()
        tools = {"old": folder/"old", "new": folder/"new"}
        solver = folder/".venv/bin/z3"
        solver.parent.mkdir(parents=True)
        for src, dst in [(args.previous, tools["old"]), ("kern", tools["new"]), (".venv/bin/z3", solver)]:
            shutil.copy2(src, dst)
            print(dst.name, sha256(dst.read_bytes()).hexdigest())
        rows = list(collect(folder, tools))
    with args.csv.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    with args.csv.open(newline="") as data:
        reader = csv.reader(data)
        next(reader)
        for row in summarize(reader):
            print(*row)


if __name__ == "__main__":
    main()
