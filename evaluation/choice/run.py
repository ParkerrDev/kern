"""Replay changed field programs and two unchanged controls at separate request sizes."""
import argparse
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.field.cases import TASKS, fixtures
from evaluation.field.run import TIMER, digest, example, measure, source, validate
from evaluation.field.volume import jobs
from evaluation.observe import Capture, write_report

LABELS = ("prior", "metal", "gcc", "pomar")
CONTROLS = {"pairs", "palindromes"}
COUNT_CONTROLS = {"common", "edit", "lis", "palindromes", "water"}


def order(session, task, size, block):
    rng = random.Random(f"choice/{session}/{task}/{size}/{block//4}")
    labels = rng.sample(LABELS, 4)
    return [labels[(block + i) % 4] for i in (0, 1, 3, 2)]


def prepare(work, prior, controls):
    programs = {}
    for task in TASKS:
        folder = work / task
        folder.mkdir()
        kn = source(task, "Metal")
        programs[task] = paths = {}
        for label, src, cmd in (
            ("prior", kn, [prior, "build", kn, "--io", "--opt"]),
            ("metal", kn, ["./metal", "build", kn, "--io", "--opt"]),
            ("gcc", source(task, "C"), ["gcc", "-O3", source(task, "C")]),
            ("pomar", source(task, "Pomarlang"),
             ["pomar", "build", source(task, "Pomarlang"), "--release", "--cc=clang"]),
        ):
            if label == "gcc" and paths["prior"] == paths["metal"] and task not in controls:
                break
            exe = folder / label
            subprocess.run([*cmd, "-o", exe], capture_output=True, timeout=90, check=True)
            paths[label] = dict(source=digest(src), artifact=digest(exe), bytes=exe.stat().st_size)
            args, expected = zip(*fixtures(task), strict=True)
            validate(exe, args, sum(expected))
        if "gcc" in paths:
            for label in paths:
                for text, value in fixtures(task):
                    validate(folder / label, [text], value)
    return programs


def run(work, prior, session, cpu, capture, counts=False):
    os.sched_setaffinity(0, {cpu})
    meter = work / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True)
    programs = prepare(work, prior, COUNT_CONTROLS if counts else CONTROLS)
    rows = []
    for task, block, _, long_args, long_reply in jobs(session):
        if "gcc" not in programs[task]:
            continue
        for args, reply in (example(task, "Batch", block, session), (long_args, long_reply)):
            size = len(args)
            for label in order(session, task, size, block):
                with capture.trial(task + "/" + str(size), label, block):
                    counters, output = measure(meter, [work / task / label, *args])
                    if output != f"{reply}\n".encode():
                        raise ValueError((task, size, block, label))
                rows.append([task, size, block, label, *counters, reply])
        if block == 11:
            print(task, flush=True)
    return dict(session=session, cpu=cpu, programs=programs, meter=digest(meter),
                prior=digest(prior), metal=digest(Path("metal")),
                tools={t: subprocess.check_output([t, "--version"], text=True).splitlines()[0]
                       for t in ("gcc", "pomar", "clang")},
                columns=["task", "size", "block", "label", "wall_ns", "cpu_us", "rss_kib",
                         "minor_faults", "major_faults", "involuntary_switches", "reply"], runs=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--counts", action="store_true", help="use byte count controls")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as folder, Capture(host, exclude=[args.cpu]) as capture:
        report = run(Path(folder), args.prior.resolve(), args.session, args.cpu, capture, args.counts)
    info = capture.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
    write_report(args.output, report)
