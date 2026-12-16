"""Local, unscored fresh checks of overlapping immutable list reads."""
import argparse
import csv
from hashlib import sha256
from itertools import permutations
import json
import os
from pathlib import Path
import random
import shutil
import statistics
import subprocess
import tempfile
from time import monotonic_ns

from evaluation.builds.column_ranges import generated, LIMITS


NAMES = ("old", "new", "copy")
HEADER = "case round order old_ns new_ns copy_ns".split()
ROUNDS = 30
CASES = (*LIMITS, "slide", "shrink", "short", "collision", "three_columns")
ROOT = Path(__file__).resolve().parent/"history/list_blocks"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source(case):
    if case in LIMITS:
        return generated(LIMITS[case])
    # Each 206-word list and its count occupy 2048 descriptor bytes.
    # Columns a, c and e therefore share sets in the two-way cache.
    collision = case in ("collision", "three_columns")
    columns = "abcde" if collision else "a"
    lines = []
    for i, column in enumerate(columns):
        words = " ".join(str(j % 7 - 3 + i) for j in range(206 if collision else 256))
        lines.append(f"list {column} {{{words}}}")
    order = {"collision": "ae", "three_columns": "ace"}.get(case, "a")
    for i in range(1000):
        column = order[i % len(order)]
        lo, hi = {"slide": (i % 65, i % 65 + 189), "shrink": (i % 110, 255 - i % 110),
                  "short": (i % 150, i % 150 + 3), "collision": (0, 205 - (i//2) % 3),
                  "three_columns": (0, 205 - (i//3) % 3)}[case]
        lines.append(f"fn f{i}(x)={column}[clamp(x,{lo},{hi})]")
    lines.append("fn main(x)=f0(x)")
    return "\n".join(lines)+"\n"


def schedule():
    rng = random.Random(161600)
    for case in CASES:
        orders = list(permutations(NAMES))*(ROUNDS//6)
        rng.shuffle(orders)
        for i, order in enumerate([NAMES, *orders]):
            yield case, i, order


def images(tools, path, work):
    output = work/"image"
    result = {}
    for target in ("x86_64", "aarch64", "wasm32"):
        hashes = set()
        for name in ("old", "new"):
            output.unlink(missing_ok=True)
            command = [tools[name], "build", path, "--target", target, "--no-solver", "-o", output]
            subprocess.run(command, timeout=20, check=True)
            if not output.stat().st_size:
                raise ValueError("empty output")
            hashes.add(digest(output))
        if len(hashes) != 1:
            raise ValueError((path, target, hashes))
        result[target] = hashes.pop()
    return result


def collect(work, tools, records):
    path = work/"case.kn"
    for case, i, order in schedule():
        if not i:
            path.write_text(source(case))
            records[case] = dict(source=digest(path), images=images(tools, path, work))
        clocks = {}
        for name in order:
            command = [tools[name], "check", path, "--no-solver"]
            start = monotonic_ns()
            subprocess.run(command, timeout=10, check=True, capture_output=True)
            clocks[name] = monotonic_ns()-start
        if i:
            yield case, i, "/".join(order), *(clocks[name] for name in NAMES)


def summarize(rows):
    for case, i, order in schedule():
        if not i:
            times = []
            continue
        row = next(rows, None)
        if not row or row[:3] != [case, str(i), "/".join(order)] or len(row) != 6:
            raise ValueError("missing or reordered check")
        values = tuple(map(int, row[3:]))
        if min(values) <= 0:
            raise ValueError("invalid duration")
        times.append(values)
        if i == ROUNDS:
            yield [case, *map(statistics.median, zip(*times)),
                   sum(b < a for a,b,c in times), sum(c < a for a,b,c in times)]
    if next(rows, None) is not None:
        raise ValueError("extra check")


def read(path):
    with path.open(newline="") as stream:
        reader = csv.reader(stream)
        if next(reader) != HEADER:
            raise ValueError("invalid columns")
        return list(summarize(reader))


def pressure():
    return {item: Path("/proc/pressure", item).read_text().splitlines()[0]
            for item in ("cpu", "io", "memory")}


def run(previous, folder):
    affinity = os.sched_getaffinity(0)
    if len(affinity) != 1:
        raise ValueError("pin to one CPU")
    folder.mkdir()
    samples = folder/"timings.csv"
    records = {}
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        work = Path(tmp).resolve()
        tools = {name: work/name for name in NAMES}
        for name, path in tools.items():
            shutil.copy2("kern-cross" if name == "new" else previous, path)
        hashes = {k: digest(p) for k,p in tools.items()}
        if hashes["old"] != hashes["copy"]:
            raise ValueError("control mismatch")
        start = pressure()
        data = list(collect(work, tools, records))
        end = pressure()
    with samples.open("x", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(data)
    metadata = dict(scored=False, cpu=list(affinity)[0], nice=os.nice(0), compilers=hashes,
                    machine=next(line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text()
                                 .splitlines() if line.startswith("model name")),
                    start=start, end=end, samples=digest(samples), runner=digest(Path(__file__)),
                    records=records, summary=read(samples),
                    columns="case old_ns new_ns copy_ns new_faster copy_faster".split())
    (folder/"run.json").write_text(json.dumps(metadata, indent=2, sort_keys=True)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=ROOT)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    if args.previous:
        run(args.previous, args.folder)
    for row in read(args.folder/"timings.csv"):
        print(*row)
