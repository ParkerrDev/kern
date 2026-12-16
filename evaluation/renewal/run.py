"""Six independent toolchains, fresh fixtures and balanced cost measurements."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import time

from evaluation.centers.run import schedule
from evaluation.field.run import COLUMNS, ENV, FLAGS, TIMER, digest, measure, sha, validate
from evaluation.observe import Capture, new_file
from .cases import LANGS, TASKS, fresh, program

PHASES = {"Build": 6, "Startup": 12, "Single": 24, "Batch": 12, "Large": 12}
COMMANDS = dict(FLAGS, Go="go build -trimpath -o {exe} {src}")


def cases(task, session, phase, k):
    rows = fresh(task)
    if phase == "Startup":
        return [], 0
    if phase == "Single":
        order = random.Random("single/"+task).sample(rows, len(rows))
        rows = [order[((session-1)*PHASES[phase]+k) % len(order)]]
    elif phase in ("Batch", "Large"):
        rng = random.Random(f"inputs/{task}/{session}/{phase}/{k}")
        q, r = divmod(256 if phase == "Batch" else 4096, len(rows))
        rows = rows*q + rng.sample(rows, r)
        rng.shuffle(rows)
    return [s for s, _ in rows], sum(y for _, y in rows)


def trials(session, task):
    for phase, count in PHASES.items():
        for k in range(-1, count):
            args, expected = cases(task, session, phase, k)
            order = schedule(session, phase, k, list(LANGS), "renewal/"+task)
            for lang in order:
                yield phase, k, lang, args, expected


def prepare(folder, task):
    paths = {}
    for lang, ext in LANGS.items():
        base = folder / lang
        base.mkdir()
        src = base / ("main."+ext)
        src.write_text(program(task, lang))
        if lang == "Metal" and subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
            raise ValueError(("format", task))
        dest = base / "bin"
        exe = dest / "main"
        cmd = [s.format(src=src, dest=dest, exe=exe) for s in COMMANDS[lang].split()]
        cmd[0] = shutil.which(cmd[0])
        paths[lang] = (cmd, exe)
    return paths


def clean(exe):
    if exe.parent.exists():
        shutil.rmtree(exe.parent)
    exe.parent.mkdir()


def task_order(session):
    tasks = list(TASKS)
    random.Random(f"renewal/{session}").shuffle(tasks)
    return tasks


def collect(work, session, cpu, observer):
    os.sched_setaffinity(0, {cpu})
    timer = work / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    rows = []
    for task in task_order(session):
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            paths = prepare(Path(tmp), task)
            for phase, k, lang, args, expected in trials(session, task):
                cmd, exe = paths[lang]
                build = phase == "Build"
                if build:
                    clean(exe)
                with observer.trial(task+"/"+phase, lang, k):
                    counters, out = measure(timer, cmd if build else [exe, *args])
                    if not build and out != f"{expected}\n".encode():
                        raise ValueError((task, lang, phase, k, expected, out[:60]))
                if build:
                    validate(exe, args, expected)
                    if k == PHASES["Build"]-1:
                        for text, y in fresh(task):
                            validate(exe, [text], y)
                    reply = [digest(exe), exe.stat().st_size]
                else:
                    reply = expected
                rows.append([task, phase, k, lang, *counters, reply])
        print(session, task, len(rows), time.strftime("%T"), flush=True)
    return rows, digest(timer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    opt = parser.parse_args()
    os.environ.update(ENV)
    versions = {"Metal": digest(Path("kern"))}
    for lang in list(LANGS)[1:]:
        cmd = COMMANDS[lang].split()[0]
        versions[lang] = subprocess.check_output(
            [cmd, "version" if lang == "Go" else "--version"], text=True).splitlines()[0]
    host = opt.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opt.cpu]) as cap:
        records, meter = collect(Path(tmp), opt.session, opt.cpu, cap)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    data = dict(session=opt.session, cpu=opt.cpu, nice=os.nice(0), columns=COLUMNS,
                versions=versions, commands=COMMANDS, env=ENV, phases=PHASES, meter=meter,
                host=info, runs=records, scripts={p.name: digest(p) for p in
                (Path(__file__), Path(__file__).with_name("cases.py"), Path(__file__).with_name("design.md"), TIMER)},
                sources={t: {l: sha(program(t, l).encode()) for l in LANGS} for t in TASKS},
                inputs={t: sha(json.dumps(fresh(t)).encode()) for t in TASKS})
    with new_file(opt.output) as stream:
        stream.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))


if __name__ == "__main__":
    main()
