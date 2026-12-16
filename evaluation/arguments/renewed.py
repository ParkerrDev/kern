"""Replay the three renewal programs whose images changed with argument promotion."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.field.run import TIMER, digest, measure, sha, validate
from evaluation.observe import Capture, new_file
from evaluation.renewal.cases import fresh, program
from evaluation.renewal.run import cases, clean, prepare
from .loops import HERE, NAMES, order

CHANGED = ("balanced", "palindromes", "bigrams")
LANG = dict(prior="Metal", metal="Metal", pomar="Pomarlang", gcc="C", go="Go")
TOOLS = tuple(LANG)
BLOCKS = 40


def setup(work, prior, pilot):
    subprocess.run(["gcc", "-O2", TIMER, "-o", work/"timer"], check=True)
    images = {}
    for task in CHANGED:
        folder = work/task
        folder.mkdir()
        commands = prepare(folder, task)
        images[task] = {}
        for label, lang in LANG.items():
            command, exe = commands[lang]
            cmd = list(command)
            if lang == "Metal":
                cmd[0] = prior if label == "prior" else pilot
            clean(exe)
            subprocess.run(cmd, check=True, timeout=60)
            dest = folder/label
            exe.rename(dest)
            for text, expected in fresh(task):
                validate(dest, [text], expected)
            images[task][label] = [digest(dest), dest.stat().st_size,
                                   sha(program(task, lang).encode())]
    return images


def trials(session):
    labels = dict(zip(NAMES, TOOLS, strict=True))
    for k in range(-1, BLOCKS):
        jobs = [(task, n) for task in CHANGED for n in (256, 4096)]
        random.Random(f"renewed/{session}/{k}").shuffle(jobs)
        for task, n in jobs:
            args, expected = cases(task, session, "Batch" if n == 256 else "Large", k)
            names = [labels[x] for x in order(session, task, n, k)]
            yield task, n, k, names, args, expected


def record(work, prior, pilot, session, cpu, output):
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    try:
        images = setup(work, prior, pilot)
    finally:
        os.sched_setaffinity(0, allowed)
    rows = []
    host = output.with_suffix(".host.json")
    with Capture(host, exclude=[cpu]) as cap:
        os.sched_setaffinity(0, {cpu})
        for task, size, k, names, args, y in trials(session):
            times = {}
            for name in names:
                with cap.trial(f"{task}/{size}", name, k):
                    counters, out = measure(work/"timer", [work/task/name, *args])
                if out != f"{y}\n".encode():
                    raise ValueError((task, size, k, name))
                times[name] = counters[0]
            rows.append([task, size, k, y, times])
    report = dict(session=session, cpu=cpu, images=images, rows=rows,
                  timer=digest(work/"timer"), prior=digest(prior), metal=digest(pilot),
                  host=dict(sha256=digest(host), risks=cap.report["risks"], acceptance="NOT_RUN"))
    with new_file(output) as stream:
        stream.write(gzip.compress(json.dumps(report).encode(), mtime=0))


def load(session):
    with gzip.open(HERE/f"renewed{session}.json.gz", "rt") as stream:
        return json.load(stream)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        record(Path(tmp), opts.prior.resolve(), opts.pilot.resolve(), opts.session, opts.cpu, opts.output)
