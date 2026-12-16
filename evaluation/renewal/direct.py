"""Compare direct register choices on every affected renewal program."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import tempfile

from evaluation.arguments.run import order
from evaluation.arithmetic.run import FILL_NAMES, collect
from evaluation.field.run import digest, measure
from evaluation.observe import Capture, new_file
from .cases import fresh, program
from .run import cases

TASKS = ("run_length", "depth", "rise", "ascent", "water", "maxsum",
         "alternating", "window", "nonadjacent", "jumps", "edit")
LANGUAGES = {"kn": "Metal", "c": "C", "go": "Go"}
BLOCKS = 48


def sources(folder, task):
    for ext, lang in LANGUAGES.items():
        (folder / ("fast."+ext)).write_text(program(task, lang))


def checks(task):
    yield [], 0
    for text, value in fresh(task):
        yield [text], value


def batches(session):
    for k in range(-1, BLOCKS):
        jobs = [(task, phase) for task in TASKS for phase in ("Batch", "Large")]
        random.Random(f"direct/{session}/{k}").shuffle(jobs)
        for task, phase in jobs:
            args, y = cases(task, session, phase, k)
            for label in order(session, "direct/"+task, phase, k):
                yield task, phase, k, FILL_NAMES[label], args, y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = opts.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opts.cpu]) as cap:
        folder = Path(tmp)
        data = collect(folder, opts.session, opts.cpu, cap, opts.prior,
                       tasks=TASKS, prepare=sources, checks_for=checks)
        rows = []
        for task, phase, k, name, args, y in batches(opts.session):
            exe = folder / task / (name+".bin")
            with cap.trial(task+"/fresh/"+phase, name, k):
                counts, out = measure(folder / "meter", [exe, *args])
            if out != f"{y}\n".encode():
                raise ValueError((task, phase, k, name))
            rows.append([task, phase, k, name, *counts, y])
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    data.update(prior=digest(opts.prior), fresh=rows, host_observation=info)
    with new_file(opts.output) as stream:
        stream.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))


if __name__ == "__main__":
    main()
