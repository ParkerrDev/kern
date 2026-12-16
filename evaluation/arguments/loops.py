"""Compare loop placement on field tasks with a single final return."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile

import tiktoken

from evaluation.arithmetic.run import command
from evaluation.field.run import TIMER, TASKS, digest, fixtures, measure, source, validate
from evaluation.observe import Capture, new_file
from .run import compact

HERE = Path(__file__).parent
EDIT = HERE.parent / "diagonal/shared"
NAMES = ("prior", "metal", "procedure", "gcc", "go")
SIZES = (256, 4096)
BLOCKS = 20


def eligible():
    for task in TASKS:
        text = source(task, "Metal").read_text()
        if "  proc solve(size) {" in text and text.count("return ") == 2:
            yield task


def inline(task):
    # The frozen inputs have one final return. Rename the accumulator
    # in balanced before introducing the outer total. Only shorten
    # updates with a single atom on the right.
    text = source(task, "Metal").read_text()
    prefix, body = text.split("  proc solve(size) {")
    body, main = body.split("  }\n\n  proc main() {")
    if body.count("return ") != 1 or not body.strip().splitlines()[-1].strip().startswith("return "):
        raise ValueError(task)
    body = body.replace("total", "balance").replace("return ", "total += ")
    prefix = prefix.replace("task {", "task {\n  var total;")
    main = main.replace("    var total = 0;\n", "")
    main = main.replace("total = total + solve(size);", body.strip())
    main = main.replace("number(1, total);\n    byte(1, 10);", "say(total);")
    text = prefix + "  proc main() {" + main
    return re.sub(r"\b(\w+) = \1 ([+-]) ([a-zA-Z0-9]+);", r"\1 \2= \3;", text)


def paths(task, folder):
    procedure = folder/"procedure.kn"
    procedure.write_text(compact("edit" if task == "column" else task))
    if task == "column":
        return [EDIT/"inline.kn"]*2 + [procedure, EDIT/"inline.c", EDIT/"inline.go"]
    path = folder/"inline.kn"
    path.write_text(inline(task))
    path.write_bytes(subprocess.check_output(["build/metalfmt", path]))
    return [path, path, procedure, source(task, "C"), source(task, "Go")]


def prepare(work, prior):
    enc = tiktoken.get_encoding("o200k_base")
    programs = {}
    subprocess.run(["gcc", "-O2", TIMER, "-o", work/"timer"], check=True)
    for task in [*eligible(), "column"]:
        folder = work/task
        folder.mkdir()
        programs[task] = {}
        for name, src in zip(NAMES, paths(task, folder), strict=True):
            exe = folder/name
            cmd = command(src, exe)
            if name == "prior":
                cmd[0] = prior
            subprocess.run(cmd, check=True, timeout=60)
            for text, y in pool(task):
                validate(exe, [text], y)
            programs[task][name] = [digest(src), len(enc.encode(src.read_text())),
                                    digest(exe), exe.stat().st_size]
    return programs


def pool(task):
    return fixtures("edit" if task == "column" else task)


def order(session, task, size, k):
    names = random.Random(f"loops/{session}/{task}/{size}/{k//10}").sample(NAMES, 5)
    row = [names[(k+i) % 5] for i in (0, 1, 4, 2, 3)]
    return row if k % 10 < 5 else row[::-1]


def trials(session):
    for k in range(-1, BLOCKS):
        jobs = [(task, n) for task in [*eligible(), "column"] for n in SIZES]
        random.Random(f"loops/{session}/{k}").shuffle(jobs)
        for task, size in jobs:
            rng = random.Random(f"loops/data/{session}/{task}/{size}/{k}")
            inputs = pool(task)
            q, r = divmod(size, len(inputs))
            rows = q*inputs + rng.sample(inputs, r)
            rng.shuffle(rows)
            args, ys = zip(*rows, strict=True)
            yield task, size, k, args, sum(ys)


def record(work, session, prior, cpu, output):
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    try:
        programs = prepare(work, prior)
    finally:
        os.sched_setaffinity(0, allowed)
    rows = []
    host = output.with_suffix(".host.json")
    with Capture(host, exclude=[cpu]) as cap:
        os.sched_setaffinity(0, {cpu})
        for task, size, k, args, y in trials(session):
            times = []
            for name in order(session, task, size, k):
                with cap.trial(f"{task}/{size}", name, k):
                    counts, out = measure(work/"timer", [work/task/name, *args])
                if out != f"{y}\n".encode():
                    raise ValueError((task, size, name, k))
                times.append(counts[0])
            rows.append([task, size, k, y, *times])
    info = cap.report
    report = dict(session=session, cpu=cpu, programs=programs, rows=rows,
                  timer=digest(work/"timer"), prior=digest(prior), metal=digest(Path("metal")),
                  host=dict(sha256=digest(host), risks=info["risks"], acceptance="NOT_RUN"))
    with new_file(output) as stream:
        stream.write(gzip.compress(json.dumps(report).encode(), mtime=0))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        record(Path(tmp), opts.session, opts.prior.resolve(), opts.cpu, opts.output)
