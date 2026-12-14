"""Verify the portable and relaxed SIMD builds, shuffled blocks and instance orders."""
import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import median

from check_halfwords import paired
from events_report import schedule
from swizzle import COPIES, ENGINES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, files_digest, modules

ARCHIVE = SRC / "history/swizzle"
RELAXED = "486a717bd8ee309ebe4c918b49aa1985dba7fd530fa168cfc30a621c20f3ba0c"
AS_RELAXED = "a7237b4bd832a079e57f5e0bc02780e2e2c1f31ebe5410931479c0e06efa64e7"


# The two studies share an emitter. Only the command-line strings differed.
# Rebuilt modules must still reproduce the recorded SHA-256 digests.
COMPILER = {
    "src/wasm_lanes.s": "94e9dc10f096216854c3b4daab288f51a058f7010cf37ab89259eb003fe3fed1",
    "src/wasm.s": "ca38898bb3f71f5fbb188a063483b935a1f3dd79d64c6a89c351945dbfcedeed",
    "src/session.s": "1a617f4c4249efcd68d20b64464c2cab12f0576054445b472c1738228b8ff7c1",
    "src/driver.s": "9c1d0993c67a754ce5d433e87a9db17f4ed7aa57c820833f31a0c9e3782f1dfb",
}


def validate(data, shape, hashes, historical=False):
    sources = files_digest()
    if historical:
        sources.update(COMPILER)
        # The command-line strings still used the earlier name during timing.
        sources["src/driver.s"] = "ea7cdc4afeaa7074dc43a543324e5bc35ad7985df1d2dc77c4a6a05dda51311c"
    check_trials(data, shape, hashes, sources, NAMES)


def check_trials(data, shape, hashes, sources, names, *, shapes=SHAPES, passes=PASSES, tools=None,
                 orders=ORDERS, rounds=ROUNDS):
    w, h = shapes[shape]
    if tools is None:
        tools = {"asc":"Version 0.28.9", "wasm2wat":"1.0.42", "wat2wasm":"1.0.42"}
    if data["sources"] != sources or data["sha256"] != hashes:
        raise ValueError(f"Changed {shape} sources or binaries")
    if data["tools"] != tools:
        raise ValueError(f"Review tool versions for {shape}")
    if (list(data["engines"]) != list(orders) or len(data["affinity"]) != 1 or
            type(data["affinity"][0]) is not int or data["affinity"][0] < 0 or
            data["conditions"]["acceptance"] != "NOT_RUN" or data["conditions"]["samples"] <= 0):
        raise ValueError(f"Missing {shape} trial metadata")
    for tick, (side, (swap, reverse)) in enumerate(orders.items()):
        engines = data["engines"][side]
        if tuple(engines) != (ENGINES[::-1] if tick % 2 else ENGINES):
            raise ValueError(f"Unexpected {shape} runtime order in {side}")
        for key, row in engines.items():
            if (not row["version"] or row["version"] != data["engines"]["first"][key]["version"] or
                    (row["width"], row["height"], row["count"], row["passes"]) != (w, h, w*h, passes) or
                    row["verified"] != w*h*len(names)*(rounds+3) or
                    row["creation"] != list(names[::-1] if swap else names) or
                    row["order"] != schedule(reverse, names)[:rounds] or tuple(row["samples"]) != names or
                    any(len(values) != rounds or any(type(v) not in (int, float) or v <= 0 or
                        not isfinite(v) for v in values) for values in row["samples"].values())):
                raise ValueError(f"Invalid observations in {shape} {side} {key}")


def measurements(folder, hashes, names, validate_run, *, shapes=SHAPES):
    reference = None
    for shape in shapes:
        data = json.loads((folder / (shape+".json")).read_text())
        validate_run(data, shape, hashes)
        versions = [data["engines"]["first"][key]["version"] for key in ENGINES]
        if reference is None:
            reference = data["affinity"], versions
        if reference != (data["affinity"], versions):
            raise ValueError(f"Different CPU or runtime for {shape}")
        for key in ENGINES:
            runs = {side:engines[key]["samples"] for side, engines in data["engines"].items()}
            pooled = {name:[t for run in runs.values() for t in run[name]] for name in names}
            yield shape, key, pooled, runs


def paired_tables(folder, hashes, inputs, names, pairs):
    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, names)

    times, counts = [], []
    for shape, key, pooled, _ in measurements(folder, hashes, names, check):
        values = [f"{median(pooled[name])/PASSES:.5f}" for name in names]
        times.append("| " + " | ".join([shape, key, *values]) + " |")
        scores = [paired(pooled[a], pooled[b]) for a, b in pairs]
        counts.append("| " + " | ".join([shape, key, *scores]) + " |")
    for columns, rows in ((names, times), ([a+" vs "+b for a,b in pairs], counts)):
        header = "| Frame | Engine | " + " | ".join(columns) + " |"
        rule = "| --- | --- |" + " ---: |"*len(columns)
        yield "\n".join([header, rule, *rows])


def rows(folder, hashes):
    archived = folder.resolve() == ARCHIVE.resolve()

    def check(data, shape, digests):
        validate(data, shape, digests, historical=archived)

    for shape, key, pooled, runs in measurements(folder, hashes, NAMES, check):
        cells = [shape, key, *(f"{median(pooled[n])/PASSES:.5f}" for n in NAMES)]
        for a, b in (("Relaxed","Halfwords"), ("Relaxed","AS relaxed"), ("Halfwords","AS halfwords")):
            cells.append(paired(pooled[a], pooled[b]))
        for swap in (False, True):
            subset = [run for side, run in runs.items() if ORDERS[side][0] == swap]
            cells.append(paired(*([t for run in subset for t in run[n]] for n in ("Relaxed", "AS relaxed"))))
        yield "| " + " | ".join(cells) + " |"


def published():
    portable = json.loads((SRC / "history/halfwords/scene.json").read_text())["sha256"]
    hashes = {k:portable[k] for k in NAMES[:2]}
    hashes.update({"Relaxed":RELAXED, "AS relaxed":AS_RELAXED})
    hashes.update({copy:hashes[original] for copy, original in COPIES.items()})
    if "\n".join(rows(ARCHIVE, hashes)) not in (SRC / "swizzle.md").read_text():
        raise ValueError("Relaxed swizzle comparison changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    print(*rows(args.input, hashes), sep="\n")
