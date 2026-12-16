"""Compare compiler revisions on affected renewal programs."""
import argparse
from functools import lru_cache, partial
import gzip
import json
import os
from pathlib import Path
import random
import tempfile

from evaluation.arguments.run import order
from evaluation.arithmetic.run import FILL_NAMES, collect
from evaluation.field.cases import answer, inputs
from evaluation.field.run import digest, measure
from evaluation.observe import Capture, new_file
from .cases import fresh, program
from .run import cases

TASKS = ("run_length", "depth", "rise", "ascent", "water", "maxsum",
         "alternating", "window", "nonadjacent", "jumps", "edit")
LANGUAGES = {"kn": "Metal", "c": "C", "go": "Go"}
BLOCKS = 48
STUDIES = {"direct": TASKS, "updates": ("collatz", "modpower"),
           "accumulate": ("window", "smoothing"),
           "flags": ("factors", "lis", "balanced", "bigrams", "csv_fields")}


def study_program(study, task, lang):
    if study == "flags":
        if task == "csv_fields":
            from .csv.run import source
            return source("fast." + next(ext for ext, name in LANGUAGES.items() if name == lang))
        if task in ("balanced", "bigrams"):
            from evaluation.arguments.run import compact
            from evaluation.field.run import source as field_source
            return compact(task) if lang == "Metal" else field_source(task, lang).read_text()
    if study == "accumulate" and task == "smoothing":
        if lang == "Metal":
            return Path(__file__).with_name("accumulator.kn").read_text()
        ext = "c" if lang == "C" else "go"
        return (Path(__file__).parents[1] / "signals" / task / f"candidate.{ext}").read_text()
    return program(task, lang)


def phases(study, task):
    if study == "flags" and task == "csv_fields":
        return ("Batch", "Large", "plain256", "plain4096", "mixed256", "mixed4096")
    if study == "accumulate":
        return ("Batch", "Large", "Long256", "Long4096")
    return ("Batch", "Large")


@lru_cache(None)
def full_length(task):
    from evaluation.signals.smoothing.offset import samples
    return [(text, answer(task, text)) for text, _ in samples("long")]


def long_cases(task, session, phase, k):
    if task == "csv_fields":
        from .csv.run import samples
        pool = samples(phase[:5])
        size = int(phase[5:])
        rng = random.Random(f"flags/{session}/{phase}/{k}")
    else:
        size = int(phase.removeprefix("Long"))
        rng = random.Random(f"accumulate/{task}/{session}/{phase}/{k}")
        pool = full_length(task)
    q, r = divmod(size, len(pool))
    rows = pool*q + rng.sample(pool, r)
    rng.shuffle(rows)
    return [s for s, _ in rows], sum(y for _, y in rows)


def sources(folder, task, study="direct"):
    for ext, lang in LANGUAGES.items():
        (folder / ("fast."+ext)).write_text(study_program(study, task, lang))


def checks(task):
    yield [], 0
    for text, value in fresh(task):
        yield [text], value


@lru_cache(None)
def unused(task):
    excluded = set(inputs(task)) | {s for s, _ in fresh(task)}
    return [(s, answer(task, s)) for i in range(1, 20001) if (s := str(i)) not in excluded]


def distinct(task, session, phase, k):
    rng = random.Random(f"updates/{task}/{session}/{phase}/{k}")
    rows = rng.sample(unused(task), 256 if phase == "Batch" else 4096)
    return [s for s, _ in rows], sum(y for _, y in rows)


def batches(session, study="direct"):
    select = distinct if study == "updates" else cases
    for k in range(-1, BLOCKS):
        jobs = [(task, phase) for task in STUDIES[study] for phase in phases(study, task)]
        random.Random(f"{study}/{session}/{k}").shuffle(jobs)
        for task, phase in jobs:
            choose = long_cases if phase not in ("Batch", "Large") else select
            args, y = choose(task, session, phase, k)
            for label in order(session, study+"/"+task, phase, k):
                yield task, phase, k, FILL_NAMES[label], args, y


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", choices=STUDIES, default="direct")
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--session", type=int, choices=(1, 2), required=True)
    parser.add_argument("--prior", type=Path, required=True)
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    os.environ.update(GOMAXPROCS="1", GOFLAGS="-p=1")
    host = opts.output.with_suffix(".host.json")
    with tempfile.TemporaryDirectory(dir="build") as tmp, Capture(host, exclude=[opts.cpu]) as cap:
        folder = Path(tmp)
        data = collect(folder, opts.session, opts.cpu, cap, opts.prior,
                       tasks=STUDIES[opts.study], prepare=partial(sources, study=opts.study),
                       checks_for=checks)
        rows = []
        for task, phase, k, name, args, y in batches(opts.session, opts.study):
            exe = folder / task / (name+".bin")
            with cap.trial(task+"/fresh/"+phase, name, k):
                counts, out = measure(folder / "meter", [exe, *args])
            if out != f"{y}\n".encode():
                raise ValueError((task, phase, k, name))
            rows.append([task, phase, k, name, *counts, y])
    info = {k: cap.report[k] for k in ("samples", "risks", "gaps", "review")}
    info.update(sha256=digest(host), acceptance="NOT_RUN")
    data.update(prior=digest(opts.prior), fresh=rows, host_observation=info)
    with new_file(opts.output) as stream:
        stream.write(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))


if __name__ == "__main__":
    main()
