"""Paired local builds of guarded selections and an unchanged control."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import tempfile

from evaluation.builds import divisor_guards

CASES = {
    "minimum": ("min(x,2)", lambda x: min(x, 2)),
    "maximum": ("max(x,-2)", lambda x: max(x, -2)),
    "median": ("median(-2,x,2)", lambda x: sorted((-2, x, 2))[1]),
    "clamp": ("clamp(x,-2,2)", lambda x: min(max(x, -2), 2)),
    "control": ("x", lambda x: x),
}
HEADER = "mode case round order tool ns queries sha256".split()
ROUNDS = 30


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def schedule():
    rng = random.Random(81342)
    for mode in ("process", "incremental"):
        for case in CASES:
            orders = [True, False]*(ROUNDS//2)
            rng.shuffle(orders)
            for i, reverse in enumerate([False, *orders]):
                yield mode, case, i, ("new", "old") if reverse else ("old", "new")


def collect(folder, tools):
    src, out = folder/"case.kn", folder/"image"
    sessions = {}
    try:
        for mode, case, i, order in schedule():
            if mode == "incremental" and not sessions:
                for name, tool in tools.items():
                    sessions[name] = subprocess.Popen([tool, "session", "--incremental"],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            expr, divisor = CASES[case]
            n = 100+i
            src.write_text(f"fn main(x)=if x!=0 {{{n}/({expr})}} else {{0}}")
            pair = []
            for rank, name in enumerate(order):
                out.unlink(missing_ok=True)
                cmd = ("build", str(src), "-o", str(out))
                ns, queries = divisor_guards.run_one(tools[name], sessions.get(name), cmd)
                pair.append((mode, case, i, rank, name, ns, queries, digest(out)))
            if pair[0][-1] != pair[1][-1]:
                raise ValueError(pair)
            for x in (-7, -2, -1, 0, 1, 2, 7):
                d = divisor(x)
                expected = n//abs(d)*(-1 if d < 0 else 1) if x else 0
                if subprocess.check_output([out, str(x)], timeout=5) != f"{expected}\n".encode():
                    raise ValueError((case, x, n))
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
            ns, queries, image = row[5:]
            count = 2 if name == "old" and case != "control" else 0
            if int(ns) <= 0 or queries != (str(count) if mode == "incremental" else ""):
                raise ValueError(row)
            images.add(bytes.fromhex(image))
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
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cpu = os.sched_getaffinity(0)
    if len(cpu) != 1:
        parser.error("pin to one logical CPU")
    args.output.mkdir()
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        folder = Path(tmp).resolve()
        tools = {"old": folder/"old", "new": folder/"new"}
        solver = folder/".venv/bin/z3"
        solver.parent.mkdir(parents=True)
        for src, dst in [(args.previous, tools["old"]), ("kern", tools["new"]), (".venv/bin/z3", solver)]:
            shutil.copy2(src, dst)
        rows = list(collect(folder, tools))
    path = args.output/"timings.csv"
    with path.open("x", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    with path.open(newline="") as data:
        reader = csv.reader(data)
        next(reader)
        summary = list(summarize(reader))
    metadata = dict(scored=False, logical_cpu=cpu.pop(), nice=os.nice(0),
                    previous_compiler_sha256=digest(args.previous), current_compiler_sha256=digest("kern"),
                    solver_sha256=digest(".venv/bin/z3"), csv_sha256=digest(path),
                    runner_sha256=digest(__file__), session_runner_sha256=digest(divisor_guards.__file__),
                    summary=summary)
    (args.output/"run.json").write_text(json.dumps(metadata, indent=2, sort_keys=True)+"\n")
    for row in summary:
        print(*row)


if __name__ == "__main__":
    main()
