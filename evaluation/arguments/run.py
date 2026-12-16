"""Compare the argument adapter on the complete frozen field."""
import argparse
import gzip
import json
import os
from pathlib import Path
import platform
import random
import shutil
import subprocess
import tempfile

from evaluation.field.cases import TASKS, fixtures
from evaluation.field.run import TIMER, digest, example, measure, source, validate
from evaluation.field.volume import jobs
from evaluation.observe import Capture, new_file

NAMES = ("prior", "metal", "gcc", "go")
PHASES = {"Build": 4, "Startup": 12, "Single": 24, "Batch": 12, "Large": 12}


def order(session, task, phase, block):
    rng = random.Random(f"argv/{session}/{task}/{phase}/{block//4}")
    labels = rng.sample(NAMES, 4)
    return [labels[(block + i) % 4] for i in (0, 1, 3, 2)]


def commands(task, prior, work):
    kn = source(task, "Metal")
    return {
        "prior": [prior, "build", kn, "--io", "--opt", "-o", work/"prior"],
        "metal": ["./metal", "build", kn, "--io", "--opt", "-o", work/"metal"],
        "gcc": [shutil.which("gcc"), "-O3", source(task, "C"), "-o", work/"gcc"],
        "go": [shutil.which("go"), "build", "-trimpath", "-o", work/"go", source(task, "Go")],
    }


def trials(session, task, large):
    for phase, count in PHASES.items():
        for block in range(-1, count):
            args, y = large[task, block] if phase == "Large" else example(task, phase, block, session)
            for name in order(session, task, phase, block):
                yield phase, block, name, args, y


def collect(work, session, prior, cpu, capture):
    os.sched_setaffinity(0, {cpu})
    meter = work/"meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True, timeout=30)
    large = {(t, b): (args, y) for t, b, _, args, y in jobs(session)}
    tasks = list(TASKS)
    random.Random(f"argv/{session}").shuffle(tasks)
    rows, programs = [], {}
    for task in tasks:
        commands_ = commands(task, prior, work)
        programs[task] = identities = {}
        for phase, block, name, args, y in trials(session, task, large):
            exe = work/name
            build = phase == "Build"
            if build:
                exe.unlink(missing_ok=True)
            with capture.trial(task + "/" + phase, name, block):
                counters, out = measure(meter, commands_[name] if build else [exe, *args])
                if out != (b"" if build else f"{y}\n".encode()):
                    raise ValueError((task, phase, block, name))
            if build:
                lang = {"gcc": "C", "go": "Go"}.get(name, "Metal")
                identity = dict(artifact=digest(exe), bytes=exe.stat().st_size, source=digest(source(task, lang)))
                if identities.setdefault(name, identity) != identity:
                    raise ValueError(f"unstable build for {task}/{name}")
                validate(exe, args, y)
                if block == -1:
                    for text, answer in fixtures(task):
                        validate(exe, [text], answer)
            rows.append([task, phase, block, name, *counters, y])
        print(task, flush=True)
    return dict(session=session, cpu=cpu, programs=programs, meter=digest(meter), kernel=platform.release(),
                prior=digest(prior), metal=digest(Path("metal")), nice=os.nice(0),
                gcc=subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
                go=subprocess.check_output(["go", "version"], text=True).strip(),
                columns=["task", "phase", "block", "name", "wall_ns", "cpu_us", "rss_kib",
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
    with tempfile.TemporaryDirectory(dir="build") as folder, Capture(host, exclude=[args.cpu]) as capture:
        report = collect(Path(folder), args.session, args.prior.resolve(), args.cpu, capture)
    info = capture.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      review=info["review"], gaps=info["gaps"], acceptance="NOT_RUN")
    with new_file(args.output) as stream:
        stream.write(gzip.compress(json.dumps(report, sort_keys=True).encode(), mtime=0))
