"""Compare two edit stripe loops at both batch sizes."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import tempfile

from evaluation.arithmetic.run import collect
from evaluation.centers.run import schedule
from evaluation.field.run import digest, measure
from evaluation.observe import Capture, new_file
from ..tables import BLOCKS, SETS, SIZES, checks, samples

HERE = Path(__file__).parent
TASK = "edit"
STUDY = "shared-seed"
NAMES = tuple(f"{form}.{ext}" for form in ("stripe", "seed") for ext in ("kn", "c", "go"))


def source(name):
    root = HERE if name.startswith("seed.") else HERE.parent
    return (root / name).read_text()


def prepare(folder, task):
    for name in NAMES:
        (folder / name).write_text(source(name))


def batches(session):
    for k in range(-1, BLOCKS):
        jobs = [(g, n) for g in SETS for n in SIZES]
        random.Random(f"{STUDY}/{session}/{k}").shuffle(jobs)
        for group, size in jobs:
            pool = samples(group)
            rng = random.Random(f"{STUDY}/{session}/{group}/{size}/{k}")
            q, r = divmod(size, len(pool))
            rows = pool*q + rng.sample(pool, r)
            rng.shuffle(rows)
            inputs, values = zip(*rows, strict=True)
            total = sum(values)
            for name in schedule(session, f"{group}/{size}", k, NAMES, STUDY):
                yield group, size, k, name, inputs, total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = opts.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opts.cpu]) as cap:
        folder = Path(tmp)
        data = collect(folder, opts.session, opts.cpu, cap, tasks=(TASK,), names=NAMES, study=STUDY,
                       prepare=prepare, checks_for=checks)
        rows = []
        for group, size, k, name, inputs, total in batches(opts.session):
            exe = folder / TASK / (name+".bin")
            with cap.trial(f"{group}/{size}", name, k):
                counters, reply = measure(folder / "meter", [exe, *inputs])
            if reply != f"{total}\n".encode():
                raise ValueError((group, size, k, name))
            rows.append([group, size, k, name, *counters, total])
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    data.update(batches=rows, batch_columns=["group", "inputs", *data["columns"][2:]],
                host_observation=info)
    with new_file(opts.output) as stream:
        stream.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))


if __name__ == "__main__":
    main()
