"""Measure checked index offsets in the shared smoothing helper."""
import argparse
from functools import lru_cache
import os
from pathlib import Path
import random
import shutil
import tempfile

from evaluation.arguments.run import order
from evaluation.arithmetic.run import FILL_NAMES, collect
from evaluation.signals.run import checks as controls
from evaluation.field.cases import answer, fixtures
from evaluation.field.run import digest, measure
from evaluation.observe import Capture, write_report
from evaluation.renewal.cases import fresh
from .run import HERE, TASK

SETS = ("field", "fresh", "long")
SIZES = (256, 4096)
BLOCKS = 48


@lru_cache(None)
def samples(group):
    if group == "field":
        return fixtures(TASK)
    if group == "fresh":
        return fresh(TASK)
    if group != "long":
        raise ValueError(group)
    rng = random.Random("smoothing/offset/long")
    rows = []
    for _ in range(40):
        text = "".join(rng.choices("0123456789", k=256))
        rows.append((text, answer(TASK, text)))
    return rows


def prepare(folder, task):
    for ext in ("kn", "c", "go"):
        shutil.copyfile(HERE / f"shared.{ext}", folder / f"fast.{ext}")


def batches(session):
    for k in range(-1, BLOCKS):
        choices = [(group, size) for group in SETS for size in SIZES]
        random.Random(f"smoothing/offset/{session}/{k}").shuffle(choices)
        for group, size in choices:
            pool = samples(group)
            rng = random.Random(f"smoothing/offset/{group}/{size}/{session}/{k}")
            q, r = divmod(size, len(pool))
            rows = pool*q + rng.sample(pool, r)
            rng.shuffle(rows)
            args, ys = zip(*rows, strict=True)
            total = sum(ys)
            for label in order(session, group, str(size), k):
                yield group, size, k, FILL_NAMES[label], args, total


def checks(task):
    yield from controls(task)
    for text, value in samples("long"):
        yield [text], value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = args.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[args.cpu]) as cap:
        folder = Path(tmp)
        data = collect(folder, args.session, args.cpu, cap, args.prior,
                       tasks=(TASK,), prepare=prepare, checks_for=checks)
        rows = []
        for group, size, k, name, inputs, total in batches(args.session):
            exe = folder / TASK / (name+".bin")
            with cap.trial(f"{group}/{size}", name, k):
                counters, reply = measure(folder / "meter", [exe, *inputs])
            if reply != f"{total}\n".encode():
                raise ValueError((group, size, k, name))
            rows.append([group, size, k, name, *counters, total])
    data.update(prior=digest(args.prior), batches=rows,
                batch_columns=["group", "inputs", *data["columns"][2:]])
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    write_report(args.output, dict(data, host_observation=info))
