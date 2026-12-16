"""Pair jump and decode with their shifted and early-exit forms on one compiler."""
import argparse
from itertools import batched
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import tiktoken

from evaluation.field.run import ENV, TIMER, digest, measure, validate
from evaluation.observe import Capture, write_report
from evaluation.renewal.run import COMMANDS, clean
from . import run
from .test_residues import samples

FORMS = {"josephus": ("jump", "shift"), "decode": ("decode", "prefix")}


def source(task, name):
    form, ext = name.split(".")
    return run.HERE / FORMS[task][form == "new"] / ("main."+ext)


def metadata():
    info = run.metadata()
    enc = tiktoken.get_encoding(info["encoding"])
    info["scripts"]["advance.py"] = digest(Path(__file__))
    for task, entries in info["programs"].items():
        for name in entries:
            src = source(task, name)
            entries[name] = dict(source=digest(src), tokens=len(enc.encode(src.read_text())))
    return info


def prepare(root, task, name):
    folder = root / task / name
    folder.mkdir(parents=True)
    src = folder / source(task, name).name
    shutil.copyfile(source(task, name), src)
    if name.endswith(".kn") and subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(("format", src))
    exe = folder / "bin" / "main"
    cmd = COMMANDS[run.NAMES[name]].format(src=src, dest=exe.parent, exe=exe).split()
    cmd[0] = shutil.which(cmd[0])
    return cmd, exe


def verify(root):
    for task in FORMS:
        rows = samples(task)
        for name in run.NAMES:
            cmd, exe = prepare(root, task, name)
            clean(exe)
            subprocess.run(cmd, check=True, timeout=60)
            for text, y in run.fixtures(task)+run.fresh(task):
                validate(exe, [text], y)
            for batch in batched(rows, 47):
                args, values = zip(*batch, strict=True)
                validate(exe, args, sum(values))
            print(task, name, len(rows), digest(exe), flush=True)


def collect(root, session, cpu, observer):
    os.sched_setaffinity(0, {cpu})
    timer = root / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", timer], check=True)
    rows = []
    for task in run.TASKS if session == 1 else reversed(run.TASKS):
        paths = {n: prepare(root, task, n) for n in run.NAMES}
        for phase, k, name, args, expected in run.trials(task, session):
            cmd, exe = paths[name]
            build = phase == "Build"
            if build:
                clean(exe)
            with observer.trial(task+"/"+phase, name, k):
                stats, out = measure(timer, cmd if build else [exe, *args])
            if build:
                validate(exe, args, expected)
                if k == run.PHASES["Build"]-1:
                    for s, y in run.fixtures(task)+run.fresh(task):
                        validate(exe, [s], y)
                reply = [digest(exe), exe.stat().st_size]
            else:
                if out != f"{expected}\n".encode():
                    raise ValueError((task, name, phase, k))
                reply = expected
            rows.append([task, phase, k, name, *stats, reply])
    return dict(runs=rows, meter=digest(timer))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--session", type=int, choices=(1, 2))
    parser.add_argument("output", type=Path, nargs="?")
    opt = parser.parse_args()
    os.environ.update(ENV)
    if all(v is None for v in vars(opt).values()):
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            verify(Path(tmp))
        return
    if None in vars(opt).values():
        parser.error("provide cpu, session and output together")
    versions = {"Metal": digest(Path("kern"))}
    for lang in run.TOOLS[1:]:
        cmd = COMMANDS[lang].split()[0]
        versions[lang] = subprocess.check_output(
            [cmd, "version" if lang == "Go" else "--version"], text=True).splitlines()[0]
    host = opt.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opt.cpu]) as cap:
        records = collect(Path(tmp), opt.session, opt.cpu, cap)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(opt.output, dict(session=opt.session, cpu=opt.cpu, nice=os.nice(0),
                                  versions=versions, host=info, **records, **metadata()))


if __name__ == "__main__":
    main()
