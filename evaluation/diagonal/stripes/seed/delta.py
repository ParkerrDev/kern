"""Replay the six-way boundary difference comparison."""
import argparse
import gzip
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.centers.run import schedule
from evaluation.field.run import TIMER, measure
from evaluation.observe import Capture, new_file
from ..tables import SETS, SIZES, batches

HERE = Path(__file__).parent
NAMES = ("seed", "gcc", "go", "difference", "delta", "split")


def source(name):
    if name == "seed":
        return (HERE / "seed.kn").read_text()
    if name in ("gcc", "go"):
        ext = "go" if name == "go" else "c"
        return (HERE.parent / ("stripe." + ext)).read_text()
    text = (HERE / "delta.kn").read_text()
    if name == "delta":
        return text
    original = "a = bor(bnot(bor(x, b)), bor(wrap_add(q, q), down[j]));"
    if name == "difference":
        return text.replace(original, "a = bor(bor(wrap_add(q, q), down[j]), bnot(bor(x, b)));")
    if name == "split":
        return text.replace(original, "a = bor(wrap_add(q, q), down[j]);\n        a = bor(a, bnot(bor(x, b)));")
    raise ValueError(name)


def build(folder):
    subprocess.run(["gcc", "-O2", TIMER, "-o", folder/"timer"], check=True)
    for name in NAMES:
        ext = {"gcc": "c", "go": "go"}.get(name, "kn")
        src = folder / (("stripe" if ext != "kn" else name) + "." + ext)
        src.write_text(source(name))
        subprocess.run(command(src, folder/name), check=True, timeout=90)


def trials(session):
    for group, size, k, label, args, total in batches(session):
        if label == "fast.kn":
            key = group + str(size)
            yield key, k, schedule(session, key, k, NAMES, "chain13"), args, total


def run(folder, session, cpu, output):
    build(folder)
    rows = {}
    with Capture(output.with_suffix(".host.json"), exclude=[cpu]) as cap:
        os.sched_setaffinity(0, {cpu})
        for key, k, names, args, expected in trials(session):
            block = {}
            for name in names:
                with cap.trial(key, name, k):
                    counts, result = measure(folder/"timer", [folder/name, *args])
                if result != f"{expected}\n".encode():
                    raise ValueError((key, k, name))
                block[name] = counts[0]
            if k >= 0:
                rows.setdefault(key, []).append(block)
    with new_file(output) as stream:
        stream.write(gzip.compress(json.dumps(rows).encode(), mtime=0))


def load(session):
    with gzip.open(HERE / f"delta{session}.json.gz", "rt") as stream:
        return json.load(stream)


def ratios(data, key, name, peer):
    values = sorted(r[name] / r[peer] for r in data[key])
    return median(values), values[16], values[-17], sum(x < 1 for x in values)


def summary():
    for session in (1, 2):
        data = load(session)
        for group in SETS:
            for size in SIZES:
                key = group + str(size)
                for name in NAMES[3:]:
                    for peer in NAMES[:3]:
                        stats = ratios(data, key, name, peer)
                        print(session, key, name, peer, *(round(v, 5) for v in stats))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=int, choices=(1, 2))
    parser.add_argument("--cpu", type=int)
    parser.add_argument("output", nargs="?", type=Path)
    opts = parser.parse_args()
    if opts.output is None:
        summary()
    elif opts.cpu is None or opts.session is None:
        parser.error("recording requires --cpu and --session")
    else:
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            run(Path(tmp), opts.session, opts.cpu, opts.output)
