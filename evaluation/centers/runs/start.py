"""Measure the run start cursor and two shorter center schedules."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.centers.run import prepare
from evaluation.field.run import TIMER, digest, fixtures, measure, validate
from evaluation.observe import Capture, new_file
from evaluation.renewal.cases import fresh
from .study import HERE, TASK, checks

NAMES = ("start.kn", "short.kn", "divide.kn", "advance.kn",
         "short.c", "short.go", "centers.c", "centers.go")
CACHE = ("cache.kn", "reload.kn", "cache_gt.kn", "reload_gt.kn",
         "start.kn", "short.c", "centers.c", "short.go")
PHASES = {"build": 16, "empty": 24, "single": 48,
          "field256": 48, "fresh256": 48, "field4096": 48, "fresh4096": 48}


def source(name):
    return (HERE.parent if name.startswith("centers.") else HERE)/name


def trials(session, names=NAMES):
    field = fixtures(TASK)
    pools = {"field": field, "fresh": fresh(TASK)}
    for k in range(-1, max(PHASES.values())):
        keys = [key for key, count in PHASES.items() if k < count]
        random.Random(f"run-start/{session}/{k}").shuffle(keys)
        for key in keys:
            rng = random.Random(f"run-start/{session}/{key}/{k//8}")
            labels = rng.sample(names, 8)
            order = [labels[(k+i) % 8] for i in (0, 1, 7, 2, 6, 3, 5, 4)]
            if key == "empty":
                rows = []
            elif key in ("single", "build"):
                rows = [field[k % len(field)]]
            else:
                pool = pools[key[:5]]
                rng = random.Random(f"run-start/input/{session}/{key}/{k}")
                q, r = divmod(int(key[5:]), len(pool))
                rows = pool*q + rng.sample(pool, r)
                rng.shuffle(rows)
            yield key, k, order, [s for s, _ in rows], sum(y for _, y in rows)


def builds(work, names=NAMES):
    inputs = work/"sources"
    inputs.mkdir()
    for name in names:
        (inputs/name).write_bytes(source(name).read_bytes())
    return prepare(work, inputs, names, checks(TASK))


def record(work, session, cpu, output, names=NAMES):
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    timer = work/"timer"
    try:
        subprocess.run(["gcc", "-O2", TIMER, "-o", timer], timeout=30, check=True)
        images = builds(work, names)
    finally:
        os.sched_setaffinity(0, allowed)
    rows = []
    host = output.with_suffix(".host.json")
    with Capture(host, exclude=[cpu]) as cap:
        os.sched_setaffinity(0, {cpu})
        for key, k, order, args, y in trials(session, names):
            row = {}
            for name in order:
                exe = work/name
                if key == "build":
                    exe.unlink()
                    cmd = command(work/"sources"/name, exe)
                else:
                    cmd = [exe, *args]
                with cap.trial(key, name, k):
                    counts, reply = measure(timer, cmd)
                if key == "build":
                    if reply or digest(exe) != images[name]["artifact"]:
                        raise ValueError(("build", name, k))
                    validate(exe, args, y)
                elif reply != f"{y}\n".encode():
                    raise ValueError((key, k, name))
                row[name] = counts
            rows.append([key, k, y, row])
    report = dict(session=session, cpu=cpu, images=images, rows=rows,
                  compiler=digest(Path("metal")), timer=digest(timer),
                  host=dict(sha256=digest(host), risks=cap.report["risks"], acceptance="NOT_RUN"))
    with new_file(output) as stream:
        stream.write(gzip.compress(json.dumps(report).encode(), mtime=0))


def load(session, prefix="start"):
    with gzip.open(HERE/f"{prefix}{session}.json.gz", "rt") as stream:
        return json.load(stream)


def ratios(data, key, peer, subject="start.kn"):
    values = sorted(row[subject][0]/row[peer][0] for phase, k, _, row in data["rows"]
                    if phase == key and k >= 0)
    rank = len(values)//3
    return median(values), values[rank], values[-rank-1], sum(v < 1 for v in values)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=int, choices=(1, 2))
    parser.add_argument("--cpu", type=int)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--cache", action="store_true")
    opts = parser.parse_args()
    names = CACHE if opts.cache else NAMES
    if opts.output is None:
        for session in (1, 2):
            data = load(session, "cache" if opts.cache else "start")
            for phase in PHASES:
                for peer in names[1:]:
                    print(session, phase, peer, *ratios(data, phase, peer, names[0]))
    elif opts.cpu is None or opts.session is None:
        parser.error("recording requires --cpu and --session")
    else:
        os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            record(Path(tmp), opts.session, opts.cpu, opts.output, names)
