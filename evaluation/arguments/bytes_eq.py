"""Measure checked byte equality on four tasks with fixed sources."""
import argparse
from collections import defaultdict
import gzip
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import tempfile

import tiktoken

from evaluation.arithmetic.run import command
from evaluation.centers.runs.study import HERE as RUNS
from evaluation.field.run import TIMER, digest, fixtures, measure, validate
from evaluation.observe import Capture, new_file
from evaluation.renewal.cases import fresh
from evaluation.renewal.run import cases
from .loops import EDIT, HERE, paths
from .run import NAMES, order

BASE = ("run_length", "palindromes", "bigrams")
EDIT_FORMS = ("slots", "half", "inline")
FORMS = (*BASE, *(t+"_proc" for t in BASE), "runs", *EDIT_FORMS)
PHASES = dict(Build=8, Startup=24, Single=24, Batch=40, Large=40)


def task(form):
    if form in EDIT_FORMS:
        return "edit"
    return "palindromes" if form == "runs" else form.removesuffix("_proc")


def sources(form, folder):
    if form == "runs":
        return [RUNS/("short."+ext) for ext in ("kn", "c", "go")]
    if form in EDIT_FORMS:
        return [EDIT/(form+".kn"), EDIT/"inline.c", EDIT/"inline.go"]
    _, inline, procedure, c, go = paths(task(form), folder)
    return [procedure if form.endswith("_proc") else inline, c, go]


def trials(session):
    for phase, count in PHASES.items():
        for k in range(-1, count):
            forms = list(FORMS)
            random.Random(f"byte-eq/{session}/{phase}/{k}").shuffle(forms)
            for form in forms:
                args, y = cases(task(form), session, "Single" if phase == "Build" else phase, k)
                yield form, phase, k, order(session, "byte-eq/"+form, phase, k), args, y


def prepare(work, prior):
    enc = tiktoken.get_encoding("o200k_base")
    subprocess.run(["gcc", "-O2", TIMER, "-o", work/"timer"], check=True, timeout=60)
    images, commands = {}, {}
    for form in FORMS:
        folder = work/form
        folder.mkdir()
        kn, c, go = sources(form, folder)
        images[form] = {}
        for name, src in zip(NAMES, (kn, kn, c, go), strict=True):
            exe = folder/name
            cmd = command(src, exe)
            if name == "prior":
                cmd[0] = prior
            commands[form, name] = cmd
            subprocess.run(cmd, check=True, timeout=60)
            for group in (fixtures(task(form)), fresh(task(form))):
                args, ys = zip(*group, strict=True)
                validate(exe, args, sum(ys))
            images[form][name] = [digest(src), len(enc.encode(src.read_text())),
                                  digest(exe), exe.stat().st_size]
    return images, commands


def record(work, session, cpu, prior, output):
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    try:
        images, commands = prepare(work, prior)
    finally:
        os.sched_setaffinity(0, allowed)
    rows = []
    host = output.with_suffix(".host.json")
    with Capture(host, exclude=[cpu]) as cap:
        os.sched_setaffinity(0, {cpu})
        for form, phase, k, names, args, y in trials(session):
            row = {}
            for name in names:
                exe = work/form/name
                build = phase == "Build"
                if build:
                    exe.unlink()
                cmd = commands[form, name] if build else [exe, *args]
                with cap.trial(form+"/"+phase, name, k):
                    counts, reply = measure(work/"timer", cmd)
                if reply != (b"" if build else f"{y}\n".encode()):
                    raise ValueError((form, phase, k, name))
                if build:
                    if digest(exe) != images[form][name][2]:
                        raise ValueError(("build", form, k, name))
                    validate(exe, args, y)
                row[name] = counts
            rows.append([form, phase, k, y, row])
    report = dict(session=session, cpu=cpu, images=images, rows=rows,
                  prior=digest(prior), metal=digest(Path("metal")), timer=digest(work/"timer"),
                  host=dict(sha256=digest(host), risks=cap.report["risks"], acceptance="NOT_RUN"))
    with new_file(output) as stream:
        stream.write(gzip.compress(json.dumps(report).encode(), mtime=0))


def load(session):
    with gzip.open(HERE/f"bytes_eq{session}.json.gz", "rt") as stream:
        return json.load(stream)


def summary(data):
    groups = defaultdict(list)
    for form, phase, k, _, row in data["rows"]:
        if k >= 0:
            for peer in ("prior", "gcc", "go"):
                groups[form, phase, peer].append(row["metal"][0]/row[peer][0])
    for key, values in sorted(groups.items()):
        values.sort()
        rank = len(values)//3
        yield (*key, median(values), values[rank], values[-rank-1], sum(x < 1 for x in values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=int, choices=(1, 2))
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--prior", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    opts = parser.parse_args()
    if opts.output is None:
        for session in (1, 2):
            for row in summary(load(session)):
                print(session, *row)
        raise SystemExit
    if opts.session is None or opts.cpu is None or opts.prior is None:
        parser.error("recording requires --session, --cpu and --prior")
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        record(Path(tmp), opts.session, opts.cpu, opts.prior.resolve(), opts.output)
