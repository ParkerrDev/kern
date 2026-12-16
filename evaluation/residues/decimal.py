"""Compare the early return and decimal pair test on the same six input groups."""
import argparse
from itertools import batched
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import tiktoken

from evaluation.field.run import COLUMNS, ENV, TIMER, digest, measure, validate
from evaluation.observe import Capture, write_report
from evaluation.renewal.run import COMMANDS, clean
from . import distribution, run
from .test_residues import samples


def source(name):
    form, ext = name.split(".")
    folder = {"old": "prefix", "new": "decimal"}[form]
    return run.HERE / folder / ("main."+ext)


def prepare(folder, name):
    src = folder / name / source(name).name
    src.parent.mkdir()
    shutil.copyfile(source(name), src)
    if name.endswith(".kn") and subprocess.check_output(["build/metalfmt", src]) != src.read_bytes():
        raise ValueError(("format", src))
    exe = src.parent / "bin" / "main"
    cmd = [s.format(src=src, dest=exe.parent, exe=exe) for s in COMMANDS[run.NAMES[name]].split()]
    cmd[0] = shutil.which(cmd[0])
    return cmd, exe


def controls(session):
    yield from run.fixtures("decode")
    yield from run.fresh("decode")
    for group in distribution.GROUPS:
        yield from distribution.samples(group, session)


def verify(folder):
    for name in run.NAMES:
        cmd, exe = prepare(folder, name)
        clean(exe)
        subprocess.run(cmd, check=True, timeout=60)
        for session in (1, 2):
            for s, y in controls(session):
                validate(exe, [s], y)
        for batch in batched(samples("decode"), 47):
            args, values = zip(*batch, strict=True)
            validate(exe, args, sum(values))
        print(name, digest(exe), flush=True)


def trials(session):
    for phase, k, name, args, expected in run.trials("decode", session):
        yield "decode", phase, k, name, args, expected
    yield from distribution.trials(session)


def metadata(session):
    enc = tiktoken.get_encoding("o200k_base")
    inputs = distribution.inputs(session)
    inputs["decode"] = run.metadata()["inputs"]["decode"]
    scripts = [Path(__file__), Path(run.__file__), Path(distribution.__file__), TIMER]
    programs = {n: dict(source=digest(source(n)), tokens=len(enc.encode(source(n).read_text())))
                for n in run.NAMES}
    return dict(programs=programs, inputs=inputs, env=ENV, columns=COLUMNS,
                tiktoken=tiktoken.__version__, encoding=enc.name,
                scripts={p.name: digest(p) for p in scripts},
                commands={lang: COMMANDS[lang] for lang in run.TOOLS})


def collect(root, session, cpu, cap):
    os.sched_setaffinity(0, {cpu})
    meter = root / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True)
    paths = {name: prepare(root, name) for name in run.NAMES}
    rows = []
    for group, phase, k, name, args, y in trials(session):
        cmd, exe = paths[name]
        build = phase == "Build"
        if build:
            clean(exe)
        with cap.trial(group+"/"+phase, name, k):
            counters, out = measure(meter, cmd if build else [exe, *args])
        if build:
            validate(exe, args, y)
            if k == run.PHASES["Build"]-1:
                for text, value in controls(session):
                    validate(exe, [text], value)
            reply = [digest(exe), exe.stat().st_size]
        else:
            if out != f"{y}\n".encode():
                raise ValueError((group, phase, k, name))
            reply = y
        rows.append([group, phase, k, name, *counters, reply])
    return dict(runs=rows, meter=digest(meter))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", choices=(1, 2), type=int)
    parser.add_argument("--cpu", type=int)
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
                                  versions=versions, host=info, **records, **metadata(opt.session)))


if __name__ == "__main__":
    main()
