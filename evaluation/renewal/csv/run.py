"""Compare a quote flag and a signed separator on single-record CSV inputs."""
import argparse
from functools import lru_cache
import gzip
import json
import os
from pathlib import Path
import random
import tempfile

from evaluation.arithmetic.run import NAMES, collect
from evaluation.centers.run import schedule
from evaluation.field.cases import answer, fixtures
from evaluation.field.run import digest, measure
from evaluation.observe import Capture, new_file
from ..cases import fresh, program

HERE = Path(__file__).parent
TASK = "csv_fields"
STUDY = "signed-separator"
GROUPS = ("fresh", "plain", "mixed")
SIZES = (256, 4096)
BLOCKS = 48


def source(name):
    form, ext = name.split(".")
    if form == "fast":
        return (HERE / name).read_text()
    return program(TASK, {"kn": "Metal", "c": "C", "go": "Go"}[ext])


def prepare(folder, task):
    for name in NAMES:
        (folder / name).write_text(source(name))


@lru_cache(None)
def samples(group):
    if group == "fresh":
        return fresh(TASK)
    if group not in ("plain", "mixed"):
        raise ValueError(group)
    rng = random.Random(f"{STUDY}/{group}")
    fields = ["", "xyz", "0", "ab", "A3", "longer"]
    if group == "mixed":
        fields += ['"a,b"', '"c""d"', '""', '",,,"', '"s"']
    rows = []
    for _ in range(40):
        text = rng.choice(fields)
        while len(text) < 248:
            text += "," + rng.choice(fields)
        text += "," + "z"*(255-len(text))
        rows.append((text, answer(TASK, text)))
    return rows


def checks(task):
    yield [], 0
    for pool in [fixtures(task), *map(samples, GROUPS)]:
        for text, value in pool:
            yield [text], value


def batches(session):
    for k in range(-1, BLOCKS):
        jobs = [(g, n) for g in GROUPS for n in SIZES]
        random.Random(f"{STUDY}/{session}/{k}").shuffle(jobs)
        for group, size in jobs:
            pool = samples(group)
            rng = random.Random(f"{STUDY}/{session}/{group}/{size}/{k}")
            q, r = divmod(size, len(pool))
            rows = pool*q + rng.sample(pool, r)
            rng.shuffle(rows)
            inputs, values = zip(*rows, strict=True)
            total = sum(values)
            for name in schedule(session, f"{group}/{size}", k, NAMES, STUDY):
                yield group, size, k, name, inputs, total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = opts.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opts.cpu]) as cap:
        folder = Path(tmp)
        data = collect(folder, opts.session, opts.cpu, cap, tasks=(TASK,), study=STUDY,
                       prepare=prepare, checks_for=checks)
        rows = []
        for group, size, k, name, inputs, total in batches(opts.session):
            exe = folder / TASK / (name+".bin")
            with cap.trial(f"{group}/{size}", name, k):
                counters, reply = measure(folder / "meter", [exe, *inputs])
            if reply != f"{total}\n".encode():
                raise ValueError((group, size, k, name))
            rows.append([group, size, k, name, *counters, total])
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    data.update(batches=rows, batch_columns=["group", "inputs", *data["columns"][2:]],
                host_observation=info)
    with new_file(opts.output) as stream:
        stream.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))


if __name__ == "__main__":
    main()
