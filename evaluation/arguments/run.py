"""Compare compilers or source variants on the complete frozen field."""
import argparse
import gzip
import json
import os
from pathlib import Path
import platform
import random
import re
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


def compact(task):
    """Apply only the substitutions used by these pinned field programs."""
    text = source(task, "Metal").read_text()
    before, body = text.split("  proc main() {")
    body = body.replace("      let size = arg(pos, data);\n", "")
    body = body.replace("solve(size)", "solve(arg(pos, data))")
    body = body.replace("parse64(data, 0, size)", "arg.i64(data, pos)")
    body = body.replace("number(1, total);\n    byte(1, 10);", "say(total);")
    text = before + "  proc main() {" + body
    # In this corpus additive updates have an atomic, multiplicative
    # or fully parenthesized RHS. Require an atom for *=, /= and %= so
    # x = x * y % d retains the original grouping and overflow check.
    text = re.sub(r"\b(\w+) = \1 ([+-]) ", r"\1 \2= ", text)
    return re.sub(r"\b(\w+) = \1 ([*/%]) (\w+);", r"\1 \2= \3;", text)


def prepare(work):
    paths = {}
    for task in TASKS:
        folder = work / task
        folder.mkdir()
        original, shorter = folder / "full.kn", folder / "main.kn"
        original.write_bytes(source(task, "Metal").read_bytes())
        shorter.write_text(compact(task))
        if subprocess.check_output(["build/metalfmt", shorter]) != shorter.read_bytes():
            raise ValueError(f"format mismatch in {task}")
        paths[task] = original, shorter
    return paths


def commands(task, prior, work, paths):
    kn, candidate = paths
    return {
        "prior": [prior, "build", kn, "--io", "--opt", "-o", work/"prior"],
        "metal": ["./metal", "build", candidate, "--io", "--opt", "-o", work/"metal"],
        "gcc": [shutil.which("gcc"), "-O3", source(task, "C"), "-o", work/"gcc"],
        "go": [shutil.which("go"), "build", "-trimpath", "-o", work/"go", source(task, "Go")],
    }


def trials(session, task, large):
    for phase, count in PHASES.items():
        for block in range(-1, count):
            args, y = large[task, block] if phase == "Large" else example(task, phase, block, session)
            for name in order(session, task, phase, block):
                yield phase, block, name, args, y


def collect(work, session, prior, cpu, capture, variants=None):
    os.sched_setaffinity(0, {cpu})
    meter = work/"meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True, timeout=30)
    large = {(t, b): (args, y) for t, b, _, args, y in jobs(session)}
    tasks = list(TASKS)
    random.Random(f"argv/{session}").shuffle(tasks)
    rows, programs = [], {}
    for task in tasks:
        paths = variants[task] if variants else (source(task, "Metal"),)*2
        commands_ = commands(task, "./metal" if variants else prior, work, paths)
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
                src = paths[1] if name == "metal" else source(task, lang)
                identity = dict(artifact=digest(exe), bytes=exe.stat().st_size, source=digest(src))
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
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prior", type=Path)
    mode.add_argument("--compact", action="store_true", help="vary source with one compiler")
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as folder:
        work = Path(folder)
        paths = prepare(work) if args.compact else None
        prior = Path("metal") if args.compact else args.prior.resolve()
        with Capture(host, exclude=[args.cpu]) as capture:
            report = collect(work, args.session, prior, args.cpu, capture, paths)
    info = capture.report
    report["host_observation"] = dict(sha256=digest(host), samples=info["samples"], risks=info["risks"],
                                      review=info["review"], gaps=info["gaps"], acceptance="NOT_RUN")
    with new_file(args.output) as stream:
        stream.write(gzip.compress(json.dumps(report, sort_keys=True).encode(), mtime=0))
