"""Replay immutable column checks and measure fresh processes on one CPU."""
import argparse
import csv
from hashlib import sha256
import os
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
from time import monotonic_ns

from evaluation.builds.call_ranges import compare


# Files are checked unchanged. Only image comparisons add an entry point.
PROGRAMS = {
    "objective": ("evaluation/selfhost/evidence/specialization/objective.kn",
                  "fn main(i)=secondary(i)", 1),
    "training": ("evaluation/selfhost/evidence/tuning/training.kn",
                 "fn main(i)=cost(i)", 1),
    "profile": ("examples/synthesis/profile.kn", "fn main(i)=sample(i,2)", 5),
}
LIMITS = {"full": (255,), "alternating": (255, 254), "partial": (254, 253),
          "eviction": (254, 253, 252)}
HEADER = "case pair first previous_ns current_ns".split()
PAIRS = 30


def generated(limits):
    words = " ".join(str(i % 7 - 3) for i in range(256))
    body = "".join(f"fn f{i}(x)=values[clamp(x,0,{limits[i % len(limits)]})]\n" for i in range(1000))
    return f"list values {{{words}}}\n{body}fn main(x)=f0(x)\n"


def verify(folder, previous):
    src, image = folder/"case.kn", folder/"image"
    for case, (path, entry, count) in PROGRAMS.items():
        old, new = [subprocess.check_output([tool, "smt", path], timeout=20)
                    for tool in (previous, "./kern-cross")]
        if compare(old, new) != (count, 1, 0):
            raise ValueError(f"unexpected solver changes in {case}")
        src.write_text(Path(path).read_text() + "\n" + entry + "\n")
        for target in ("x86_64", "aarch64", "wasm32"):
            images = []
            for tool in (previous, "./kern-cross"):
                image.unlink(missing_ok=True)
                flags = ["--no-solver"] if tool == "./kern-cross" and count == 1 else []
                subprocess.run([tool, "build", src, "--target", target, "-o", image, *flags],
                               check=True, timeout=20)
                images.append(image.read_bytes())
            if images[0] != images[1] or not images[0]:
                raise ValueError((case, target))
            print(case, target, count, count-1, sha256(images[0]).hexdigest())


def schedule():
    rng = random.Random(719300)
    for case in (*PROGRAMS, *LIMITS):
        order = ["previous", "current"]*(PAIRS//2)
        rng.shuffle(order)
        for pair, first in enumerate(["previous", *order]):
            yield case, pair, first


def measure(folder, previous):
    paths = {key: Path(info[0]) for key, info in PROGRAMS.items()}
    for key, limits in LIMITS.items():
        paths[key] = folder/(key+".kn")
        paths[key].write_text(generated(limits))
    for case, pair, first in schedule():
        tools = {"previous": previous, "current": "./kern-cross"}
        times = {}
        for name in (tools if first == "previous" else reversed(tools)):
            start = monotonic_ns()
            subprocess.run([tools[name], "check", paths[case]], capture_output=True, check=True, timeout=20)
            times[name] = monotonic_ns()-start
        if pair:
            yield case, pair, first, times["previous"], times["current"]


def summary(rows):
    for case, pair, first in schedule():
        if not pair:
            old, new = [], []
            continue
        row = next(rows, None)
        if not row or row[:3] != [case, str(pair), first]:
            raise ValueError("missing or reordered sample")
        a, b = map(int, row[3:])
        if min(a, b) <= 0:
            raise ValueError("invalid time")
        old.append(a)
        new.append(b)
        if pair == PAIRS:
            yield case, statistics.median(old), statistics.median(new), sum(a > b for a, b in zip(old, new))
    if next(rows, None) is not None:
        raise ValueError("trailing sample")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--previous", type=Path, help="collect with an earlier kern-cross")
    args = parser.parse_args()
    if args.previous:
        if len(os.sched_getaffinity(0)) != 1:
            parser.error("pin to one CPU")
        with tempfile.TemporaryDirectory(dir="build") as path:
            folder = Path(path)
            previous = args.previous.resolve()
            verify(folder, previous)
            rows = list(measure(folder, previous))
        with args.csv.open("x", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(HEADER)
            writer.writerows(rows)
    with args.csv.open(newline="") as data:
        reader = csv.reader(data)
        if next(reader) != HEADER:
            raise ValueError("unexpected header")
        for row in summary(reader):
            print(*row)


if __name__ == "__main__":
    main()
