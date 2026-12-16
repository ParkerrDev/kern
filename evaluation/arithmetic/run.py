"""Measure two algorithms per task in Metal, C and Go with matched inputs."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import tiktoken

from evaluation.arguments.run import compact, order
from evaluation.centers.run import schedule
from evaluation.field.run import TIMER, digest, example, measure, source, validate
from evaluation.field.volume import jobs
from evaluation.observe import Capture, write_report
from .check import HERE, TASKS, controls

PHASES = {"Build": 6, "Startup": 12, "Single": 24, "Batch": 12, "Large": 12}
NAMES = [form+"."+ext for form in ("base", "fast") for ext in ("kn", "c", "go")]
FILL_PHASES = dict(PHASES, Build=8)
FILL_NAMES = {"prior": "prior.kn", "metal": "fast.kn", "gcc": "fast.c", "go": "fast.go"}


def sources(folder, task):
    (folder / "base.kn").write_text(compact(task))
    for ext, lang in (("c", "C"), ("go", "Go")):
        shutil.copyfile(source(task, lang), folder / ("base."+ext))
    for ext in ("kn", "c", "go"):
        shutil.copyfile(HERE / task / ("fast."+ext), folder / ("fast."+ext))


def trials(session, fill=False, *, tasks=TASKS, names=NAMES, study="arithmetic"):
    large = {(t, k): (args, y) for t, k, _, args, y in jobs(session) if t in tasks}
    for task in (tasks if session == 1 else reversed(tasks)):
        for phase, count in (FILL_PHASES if fill else PHASES).items():
            for k in range(-1, count):
                args, y = large[task, k] if phase == "Large" else example(task, phase, k, session)
                if fill:
                    sequence = [FILL_NAMES[n] for n in order(session, "fill/"+task, phase, k)]
                else:
                    sequence = schedule(session, phase, k, names, study+"/"+task)
                for name in sequence:
                    yield task, phase, k, name, args, y


def command(src, exe, prior=None):
    metal = prior if src.name == "prior.kn" else "./metal"
    compiler = {".kn": [metal, "build", src, "--io", "--opt"],
                ".c": [shutil.which("gcc"), "-O3", src],
                ".go": [shutil.which("go"), "build", "-trimpath"]}
    return [*compiler[src.suffix], "-o", exe] + ([src] if src.suffix == ".go" else [])


def collect(work, session, cpu, capture, prior=None, *, tasks=TASKS, names=NAMES,
            study="arithmetic", prepare=sources, checks_for=controls):
    os.sched_setaffinity(0, {cpu})
    timer = work / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    enc = tiktoken.get_encoding("o200k_base")
    programs, rows = {}, []
    for task in tasks:
        folder = work / task
        folder.mkdir()
        prepare(folder, task)
        checks = list(checks_for(task))
        programs[task] = {}
        if prior:
            shutil.copyfile(folder / "fast.kn", folder / "prior.kn")
        for name in (FILL_NAMES.values() if prior else names):
            src, exe = folder / name, folder / (name+".bin")
            subprocess.run(command(src, exe, prior), check=True, timeout=90)
            for args, value in checks:
                validate(exe, args, value)
            programs[task][name] = dict(source=digest(src), tokens=len(enc.encode(src.read_text())),
                                        artifact=digest(exe), bytes=exe.stat().st_size)
    for task, phase, k, name, args, value in trials(session, fill=bool(prior), tasks=tasks,
                                                  names=names, study=study):
        src = work / task / name
        exe = work / task / (name+".bin")
        build = phase == "Build"
        if build:
            exe.unlink()
        cmd = command(src, exe, prior) if build else [exe, *args]
        with capture.trial(task+"/"+phase, name, k):
            counters, reply = measure(timer, cmd)
            if reply != (b"" if build else f"{value}\n".encode()):
                raise ValueError((task, phase, k, name))
        if build:
            if digest(exe) != programs[task][name]["artifact"]:
                raise ValueError(("unstable build", task, name))
            validate(exe, args, value)
        rows.append([task, phase, k, name, *counters, value])
    return dict(session=session, cpu=cpu, nice=os.nice(0), programs=programs, timer=digest(timer),
                metal=digest(Path("metal")), tiktoken=tiktoken.__version__, encoding=enc.name,
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
                go=subprocess.check_output(["go", "version"], text=True).strip(),
                columns=["task", "phase", "block", "name", "wall_ns", "cpu_us", "rss_kib",
                         "minor_faults", "major_faults", "involuntary_switches", "reply"], runs=rows)


def main(description, **options):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    if not options:
        parser.add_argument("--prior", type=Path, help="compare compilers on the fast sources")
    parser.set_defaults(prior=None)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        report = collect(Path(tmp), args.session, args.cpu, cap, args.prior, **options)
    if args.prior:
        report["prior"] = digest(args.prior)
    info = cap.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      gaps=info["gaps"], review=info["review"], acceptance="NOT_RUN")
    write_report(args.output, report)


if __name__ == "__main__":
    main(__doc__)
