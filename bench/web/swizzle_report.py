"""Verify the portable and relaxed SIMD builds, shuffled blocks and instance orders."""
import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import median

from check_halfwords import paired
from events_report import check_sdk, schedule
from swizzle import COPIES, ENGINES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, files_digest, modules

ARCHIVE = SRC / "history/swizzle"
RELAXED = "486a717bd8ee309ebe4c918b49aa1985dba7fd530fa168cfc30a621c20f3ba0c"
AS_RELAXED = "a7237b4bd832a079e57f5e0bc02780e2e2c1f31ebe5410931479c0e06efa64e7"


def validate(data, shape, hashes, historical=False):
    w, h = SHAPES[shape]
    sources = files_digest()
    if historical:
        # The command-line strings still used the earlier name during timing.
        sources["src/driver.s"] = "ea7cdc4afeaa7074dc43a543324e5bc35ad7985df1d2dc77c4a6a05dda51311c"
    if data["sources"] != sources or data["sha256"] != hashes:
        raise ValueError(f"Changed {shape} sources or binaries")
    if data["tools"] != {"asc":"Version 0.28.9", "wasm2wat":"1.0.42", "wat2wasm":"1.0.42"}:
        raise ValueError(f"Review tool versions for {shape}")
    if (list(data["engines"]) != list(ORDERS) or len(data["affinity"]) != 1 or
            type(data["affinity"][0]) is not int or data["affinity"][0] < 0 or
            data["conditions"]["acceptance"] != "NOT_RUN" or data["conditions"]["samples"] <= 0):
        raise ValueError(f"Missing {shape} trial metadata")
    for tick, (side, (swap, reverse)) in enumerate(ORDERS.items()):
        engines = data["engines"][side]
        if tuple(engines) != (ENGINES[::-1] if tick % 2 else ENGINES):
            raise ValueError(f"Unexpected {shape} runtime order in {side}")
        for key, row in engines.items():
            if (not row["version"] or row["version"] != data["engines"]["first"][key]["version"] or
                    (row["width"], row["height"], row["count"], row["passes"]) != (w, h, w*h, PASSES) or
                    row["verified"] != w*h*len(NAMES)*(ROUNDS+3) or
                    row["creation"] != list(NAMES[::-1] if swap else NAMES) or
                    row["order"] != schedule(reverse, NAMES)[:ROUNDS] or tuple(row["samples"]) != NAMES or
                    any(len(values) != ROUNDS or any(type(v) not in (int, float) or v <= 0 or
                        not isfinite(v) for v in values) for values in row["samples"].values())):
                raise ValueError(f"Invalid observations in {shape} {side} {key}")


def rows(folder, hashes):
    reference = None
    for shape in SHAPES:
        data = json.loads((folder / (shape+".json")).read_text())
        validate(data, shape, hashes, historical=folder.resolve() == ARCHIVE.resolve())
        versions = [data["engines"]["first"][key]["version"] for key in ENGINES]
        if reference is None:
            reference = data["affinity"], versions
        if reference != (data["affinity"], versions):
            raise ValueError(f"Different CPU or runtime for {shape}")
        for key in ENGINES:
            runs = {side:engines[key]["samples"] for side, engines in data["engines"].items()}
            pooled = {name:[t for run in runs.values() for t in run[name]] for name in NAMES}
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
    check_sdk(dict(bytes=2724, functions=3, optimized=9340, no_inlining=8356,
                   sha256=RELAXED), "ripples-relaxed.wasm")
    if "\n".join(rows(ARCHIVE, hashes)) not in (SRC / "swizzle.md").read_text():
        raise ValueError("Relaxed swizzle comparison changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    print(*rows(args.input, hashes), sep="\n")
