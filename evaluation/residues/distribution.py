"""Test the decode shortcut against valid, early and late zero positions."""
import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from evaluation.field.cases import answer
from evaluation.field.run import ENV, TIMER, digest, measure, sha, validate
from evaluation.observe import Capture, write_report
from evaluation.renewal.run import clean
from . import advance, run

GROUPS = ("valid", "early", "late", "pairs", "tens")
SIZES = {"Batch": 256, "Large": 4096}


@lru_cache(None)
def samples(group, session):
    rng = random.Random(f"decode-shape/{session}")
    rows = []
    for n in (32, 64, 128, 256):
        for _ in range(10):
            s = "".join(rng.choices("123456789", k=n))
            if group == "early":
                s = "30"+s[2:]
            elif group == "late":
                s = s[:-2]+"30"
            elif group == "tens":
                s = "".join("12"[int(x) % 2]+"0" for x in s[::2])
            elif group == "pairs":
                s = "".join("12"[int(x) % 2] for x in s)
            elif group != "valid":
                raise ValueError(group)
            rows.append((s, answer("decode", s)))
    return rows


def trials(session):
    for group in GROUPS if session == 1 else reversed(GROUPS):
        sampleset = samples(group, session)
        for phase, size in SIZES.items():
            for k in range(-1, run.PHASES[phase]):
                rng = random.Random(f"decode-block/{session}/{phase}/{k}")
                q, r = divmod(size, len(sampleset))
                rows = q*sampleset + rng.sample(sampleset, r)
                rng.shuffle(rows)
                args, results = zip(*rows, strict=True)
                expected = sum(results)
                for name in run.order(group, session, phase, k):
                    yield group, phase, k, name, args, expected


def inputs(session):
    return {g: sha(json.dumps(samples(g, session)).encode()) for g in GROUPS}


def collect(root, session, cpu, cap):
    os.sched_setaffinity(0, {cpu})
    meter = root / "meter"
    subprocess.run(["gcc", "-O2", TIMER, "-o", meter], check=True)
    paths, programs, rows = {}, {}, []
    for name in run.NAMES:
        cmd, exe = advance.prepare(root, "decode", name)
        clean(exe)
        subprocess.run(cmd, check=True, timeout=60)
        for group in GROUPS:
            for text, value in samples(group, session):
                validate(exe, [text], value)
        paths[name] = exe
        programs[name] = dict(source=digest(advance.source("decode", name)),
                              artifact=digest(exe), bytes=exe.stat().st_size)
    for group, phase, k, name, args, expected in trials(session):
        with cap.trial(group+"/"+phase, name, k):
            counters, out = measure(meter, [paths[name], *args])
        if out != f"{expected}\n".encode():
            raise ValueError((group, phase, name, k))
        rows.append([group, phase, k, name, *counters, expected])
    return dict(programs=programs, inputs=inputs(session), columns=run.COLUMNS,
                meter=digest(meter), runs=rows, scripts={p.name: digest(p) for p in
                    (Path(__file__), Path(advance.__file__), Path(run.__file__), TIMER)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", choices=(1, 2), type=int, required=True)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("output", type=Path)
    opt = parser.parse_args()
    os.environ.update(ENV)
    versions = {"Metal": digest(Path("kern"))}
    for lang in run.TOOLS[1:]:
        cmd = run.COMMANDS[lang].split()[0]
        versions[lang] = subprocess.check_output(
            [cmd, "version" if lang == "Go" else "--version"], text=True).splitlines()[0]
    host = opt.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opt.cpu]) as cap:
        report = collect(Path(tmp), opt.session, opt.cpu, cap)
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(opt.output, dict(session=opt.session, cpu=opt.cpu, nice=os.nice(0),
                                  versions=versions, host=info, **report))
