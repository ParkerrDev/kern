"""Compare subtraction with jumping across ring sizes."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

import tiktoken

from evaluation.field.run import ENV, TIMER, digest, measure, sha, validate
from evaluation.observe import Capture, write_report
from evaluation.renewal.run import COMMANDS, clean
from . import run

TASK = "josephus"


def source(name):
    if name.startswith("old."):
        return run.source(TASK, "new."+name[4:])
    return (run.HERE / "jump" / ("main."+name[4:])).read_text()


def prepare(folder, name):
    cmd, exe = run.prepare(folder, TASK, name)
    src = exe.parent.parent / ("main."+name[4:])
    src.write_text(source(name))
    if name.endswith(".kn") and subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(name)
    return cmd, exe


def metadata():
    info = run.metadata()
    enc = tiktoken.get_encoding(info["encoding"])
    info["scripts"]["follow.py"] = digest(Path(__file__))
    info["inputs"].pop("decode")
    info["programs"] = {TASK: {name: dict(source=sha(source(name).encode()),
                                          tokens=len(enc.encode(source(name))))
                               for name in run.NAMES}}
    return info


def collect(folder, session, observer):
    timer = folder / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True)
    paths = {name: prepare(folder, name) for name in run.NAMES}
    rows = []
    for phase, k, name, args, expected in run.trials(TASK, session):
        cmd, exe = paths[name]
        build = phase == "Build"
        if build:
            clean(exe)
        with observer.trial(TASK+"/"+phase, name, k):
            counters, out = measure(timer, cmd if build else [exe, *args])
        if build:
            validate(exe, args, expected)
            if k == run.PHASES["Build"]-1:
                for text, y in run.fixtures(TASK)+run.fresh(TASK):
                    validate(exe, [text], y)
            reply = [digest(exe), exe.stat().st_size]
        else:
            if out != f"{expected}\n".encode():
                raise ValueError((phase, k, name))
            reply = expected
        rows.append([TASK, phase, k, name, *counters, reply])
    return rows, digest(timer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    opt = parser.parse_args()
    os.environ.update(ENV)
    os.sched_setaffinity(0, {opt.cpu})
    versions = {"Metal": digest(Path("kern"))}
    for lang in run.TOOLS[1:]:
        cmd = COMMANDS[lang].split()[0]
        versions[lang] = subprocess.check_output(
            [cmd, "version" if lang == "Go" else "--version"], text=True).splitlines()[0]
    host = opt.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opt.cpu]) as cap:
        records, meter = collect(Path(tmp), opt.session, cap)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(opt.output, dict(session=opt.session, cpu=opt.cpu, nice=os.nice(0),
                                  versions=versions, meter=meter, host=info, runs=records,
                                  **metadata()))


if __name__ == "__main__":
    main()
