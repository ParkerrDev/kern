"""Measure compact and striped edit programs with checked build outputs."""
import argparse
import gzip
import json
import os
import random
from pathlib import Path
import shutil
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.centers.run import schedule
from evaluation.field.run import TIMER, digest, measure, validate
from evaluation.observe import Capture, new_file
from ..stripes.seed.delta import ratios
from ..stripes.tables import BLOCKS, batches, samples

HERE = Path(__file__).parent
STRIPES = HERE.parent / "stripes"
SOURCES = {
    "metal": HERE / "inline.kn", "gcc": HERE / "inline.c", "go": HERE / "inline.go",
    "delta": STRIPES / "seed/delta.kn", "stripe-c": STRIPES / "stripe.c",
    "stripe-go": STRIPES / "stripe.go",
}


SLOTS = {
    "slots": HERE / "slots.kn", "half": HERE / "half.kn",
    **{name: SOURCES[name] for name in ("metal", "gcc", "go", "stripe-c")},
}


STEPS = {**SLOTS, "prior-half": SLOTS["half"], "prior-metal": SLOTS["metal"]}


def build(name, src, exe, prior):
    cmd = command(src, exe)
    if name.startswith("prior-"):
        if not prior or src.suffix != ".kn":
            raise ValueError(name)
        cmd[0] = prior
    return cmd


def prepare(folder, sources=SOURCES, prior=None):
    subprocess.run(["gcc", "-O2", TIMER, "-o", folder/"timer"], check=True)
    images = {}
    args, ys = zip(*samples("field"), strict=True)
    for name, path in sources.items():
        exe = folder/name
        src = folder/path.name
        shutil.copyfile(path, src)
        subprocess.run(build(name, src, exe, prior), check=True, timeout=60)
        validate(exe, args, sum(ys))
        images[name] = [digest(path), digest(exe), exe.stat().st_size]
    return images


def cases(session):
    for key in ("build", "empty", "single"):
        for k in range(-1, BLOCKS):
            text, total = samples("field")[k % len(samples("field"))]
            yield key, k, ([text], total) if key != "empty" else ([], 0)
    for group, size, k, label, args, total in batches(session):
        if label == "fast.kn":
            yield group + str(size), k, (args, total)


def order(session, key, k, sources=SOURCES):
    if len(sources) == 8:
        rng = random.Random(f"frame-step/{session}/{key}/{k//8}")
        names = rng.sample(tuple(sources), 8)
        return [names[(k+i) % 8] for i in (0, 1, 7, 2, 6, 3, 5, 4)]
    return schedule(session, key, k, tuple(sources), "inline-edit")


def run(folder, session, cpu, output, sources=SOURCES, prior=None):
    allowed = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    images = prepare(folder, sources, prior)
    os.sched_setaffinity(0, allowed)
    timer = folder/"timer"
    rows = {}
    with Capture(output.with_suffix(".host.json"), exclude=[cpu]) as cap:
        os.sched_setaffinity(0, {cpu})
        for key, k, (args, total) in cases(session):
            block = {}
            for name in order(session, key, k, sources):
                if key == "build":
                    with tempfile.TemporaryDirectory(dir=folder) as tmp:
                        src = Path(tmp)/sources[name].name
                        shutil.copyfile(sources[name], src)
                        exe = Path(tmp)/"program"
                        with cap.trial(key, name, k):
                            counts, _ = measure(timer, build(name, src, exe, prior))
                        validate(exe, args, total)
                        if digest(exe) != images[name][1]:
                            raise ValueError(("image", name, k))
                else:
                    with cap.trial(key, name, k):
                        counts, result = measure(timer, [folder/name, *args])
                    if result != f"{total}\n".encode():
                        raise ValueError((key, k, name))
                block[name] = counts
            if k >= 0:
                rows.setdefault(key, []).append(block)
    report = dict(session=session, cpu=cpu, compiler=digest(Path("metal")),
                  images=images, timer=digest(timer), rows=rows)
    if prior:
        report["prior"] = digest(prior)
    with new_file(output) as stream:
        stream.write(gzip.compress(json.dumps(report).encode(), mtime=0))


def load(session, prefix="cost"):
    with gzip.open(HERE / f"{prefix}{session}.json.gz", "rt") as stream:
        return json.load(stream)


def wall(report):
    return {key: [{name: counts[0] for name, counts in r.items()} for r in blocks]
            for key, blocks in report["rows"].items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", type=int, choices=(1, 2))
    parser.add_argument("--cpu", type=int)
    parser.add_argument("output", nargs="?", type=Path)
    parser.add_argument("--prior", type=Path, help="previous compiler for recording steps")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--steps", action="store_true", help="compare guarded frame steps")
    mode.add_argument("--slots", action="store_true", help="compare compact source layouts")
    opts = parser.parse_args()
    if opts.prior and not opts.steps:
        parser.error("--prior requires --steps")
    sources = STEPS if opts.steps else SLOTS if opts.slots else SOURCES
    prefix = "steps" if opts.steps else "slots" if opts.slots else "cost"
    if opts.output is None:
        for session in (1, 2):
            data = wall(load(session, prefix))
            pairs = (("metal", ("gcc", "go", "delta")), ("delta", ("stripe-c", "stripe-go")))
            if opts.steps:
                pairs = tuple((name, ("prior-"+name, "slots", "gcc", "go", "stripe-c"))
                              for name in ("half", "metal"))
            elif opts.slots:
                pairs = (("slots", tuple(name for name in sources if name != "slots")),)
            for key in sorted(data):
                for name, peers in pairs:
                    for peer in peers:
                        print(session, key, name, peer,
                              *(round(x, 5) for x in ratios(data, key, name, peer)))
    elif opts.steps and not opts.prior:
        parser.error("--steps recording requires --prior")
    elif opts.cpu is None or opts.session is None:
        parser.error("recording requires --cpu and --session")
    else:
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            run(Path(tmp), opts.session, opts.cpu, opts.output, sources, opts.prior)
