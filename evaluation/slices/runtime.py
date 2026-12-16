"""Pair two Metal runtimes with matched C and Go searches on unchanged sources."""
import argparse
import os
from pathlib import Path
import random
import subprocess
import tempfile

import tiktoken

from evaluation.centers.run import prepare
from evaluation.field.run import TIMER, digest, example, measure, validate
from evaluation.field.volume import jobs
from evaluation.observe import Capture, write_report
from .run import HERE, STUDIES, controls

SEARCHES = ("common", "bigrams", "period4", "border4")


def order(session, study, size, block):
    rng = random.Random(f"findbytes/{session}/{study}/{size}/{block//4}")
    labels = rng.sample(["prior", "metal", "gcc", "go"], 4)
    return [labels[(block+i) % 4] for i in (0, 1, 3, 2)]


def binaries(folder, study, prior):
    task, form = STUDIES[study]
    names = [form+"."+ext for ext in ("kn", "c", "go")]
    folder.mkdir()
    programs = prepare(folder, HERE / task, names, controls(task))
    result = {}
    for label, name in zip(("metal", "gcc", "go"), names, strict=True):
        (folder / name).rename(folder / label)
        result[label] = programs[name]
    exe = folder / "prior"
    subprocess.run([prior, "build", HERE / task / names[0], "--io", "--opt", "-o", exe],
                   check=True, timeout=90)
    for args, value in controls(task):
        validate(exe, args, value)
    result["prior"] = dict(result["metal"], artifact=digest(exe), bytes=exe.stat().st_size)
    return result


def collect(work, session, cpu, prior, capture):
    os.sched_setaffinity(0, {cpu})
    timer = work / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    programs = {s: binaries(work / s, s, prior) for s in SEARCHES}
    targets = {STUDIES[s][0]: s for s in SEARCHES}
    rows = []
    for task, block, _, args, y in jobs(session):
        if task not in targets:
            continue
        study = targets[task]
        for data, value in (example(task, "Batch", block, session), (args, y)):
            size = len(data)
            for name in order(session, study, size, block):
                with capture.trial(f"{study}/{size}", name, block):
                    counters, out = measure(timer, [work / study / name, *data])
                    if out != f"{value}\n".encode():
                        raise ValueError((study, size, name, block))
                rows.append([study, size, block, name, *counters, value])
    return dict(metal=digest(Path("metal")), prior=digest(prior), timer=digest(timer),
                cpu=cpu, nice=os.nice(0), session=session, programs=programs,
                tiktoken=tiktoken.__version__, encoding="o200k_base",
                go=subprocess.check_output(["go", "version"], text=True).strip(),
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
                columns=["study", "size", "block", "name", "wall_ns", "cpu_us", "rss_kib",
                         "minor_faults", "major_faults", "involuntary_switches", "reply"], runs=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, args.prior.resolve(), cap)
    info = cap.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
    write_report(args.output, report)
