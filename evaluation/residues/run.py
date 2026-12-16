"""Pair the original and reduced recurrences in four languages."""
import argparse
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

import tiktoken

from evaluation.field.cases import fixtures
from evaluation.field.run import COLUMNS, ENV, TIMER, digest, measure, sha, validate
from evaluation.observe import Capture, write_report
from evaluation.renewal.cases import LANGS, fresh, program
from evaluation.renewal.run import COMMANDS, cases, clean

HERE = Path(__file__).parent
TASKS = ("josephus", "decode")
TOOLS = ("Metal", "C", "Go", "Pomarlang")
NAMES = {form+"."+LANGS[lang]: lang for form in ("old", "new") for lang in TOOLS}
PHASES = dict(Build=8, Startup=16, Single=24, Batch=16, Large=16)


def source(task, name):
    lang = NAMES[name]
    if name.startswith("old."):
        return program(task, lang)
    return (HERE / task / ("main."+LANGS[lang])).read_text()


def order(task, session, phase, k):
    rng = random.Random(f"residues/{task}/{session}/{phase}/{k//8}")
    sequence = rng.sample(list(NAMES), 8)
    return [sequence[(k+i) % 8] for i in (0, 1, 7, 2, 6, 3, 5, 4)]


def trials(task, session):
    for phase, count in PHASES.items():
        for k in range(-1, count):
            args, expected = cases(task, session, phase, k)
            for name in order(task, session, phase, k):
                yield phase, k, name, args, expected


def prepare(folder, task, name):
    lang = NAMES[name]
    base = folder / task / name
    base.mkdir(parents=True)
    src = base / ("main."+LANGS[lang])
    src.write_text(source(task, name))
    if lang == "Metal" and subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(("format", task, name))
    dest = base / "bin"
    exe = dest / "main"
    cmd = [s.format(src=src, dest=dest, exe=exe) for s in COMMANDS[lang].split()]
    cmd[0] = shutil.which(cmd[0])
    return cmd, exe


def collect(folder, session, cpu, observer):
    os.sched_setaffinity(0, {cpu})
    timer = folder / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True, timeout=30)
    rows = []
    for task in TASKS if session == 1 else reversed(TASKS):
        paths = {name: prepare(folder, task, name) for name in NAMES}
        for phase, k, name, args, expected in trials(task, session):
            cmd, exe = paths[name]
            build = phase == "Build"
            if build:
                clean(exe)
            with observer.trial(task+"/"+phase, name, k):
                counters, out = measure(timer, cmd if build else [exe, *args])
            if build:
                validate(exe, args, expected)
                if k == PHASES["Build"]-1:
                    for text, y in fixtures(task)+fresh(task):
                        validate(exe, [text], y)
                reply = [digest(exe), exe.stat().st_size]
            else:
                if out != f"{expected}\n".encode():
                    raise ValueError((task, phase, k, name, out[:80]))
                reply = expected
            rows.append([task, phase, k, name, *counters, reply])
        print(session, task, len(rows), flush=True)
    return rows, digest(timer)


def metadata():
    enc = tiktoken.get_encoding("o200k_base")
    programs = {t: {n: dict(source=sha(source(t,n).encode()), tokens=len(enc.encode(source(t,n))))
                    for n in NAMES} for t in TASKS}
    return dict(programs=programs, tiktoken=tiktoken.__version__, encoding=enc.name,
                inputs={t: sha(json.dumps(fresh(t)).encode()) for t in TASKS},
                commands={l: COMMANDS[l] for l in TOOLS}, phases=PHASES, columns=COLUMNS,
                env=ENV, scripts={p.name: digest(p) for p in (Path(__file__), TIMER)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    opt = parser.parse_args()
    os.environ.update(ENV)
    versions = {"Metal": digest(Path("kern"))}
    for lang in TOOLS[1:]:
        cmd = COMMANDS[lang].split()[0]
        versions[lang] = subprocess.check_output(
            [cmd, "version" if lang == "Go" else "--version"], text=True).splitlines()[0]
    host = opt.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opt.cpu]) as cap:
        records, meter = collect(Path(tmp), opt.session, opt.cpu, cap)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(opt.output, dict(session=opt.session, cpu=opt.cpu, nice=os.nice(0),
                                  versions=versions, meter=meter, host=info, runs=records,
                                  **metadata()))


if __name__ == "__main__":
    main()
