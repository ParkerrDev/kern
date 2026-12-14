"""Rebuild the two renderers and check the timed blocks in both orders."""
import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median

from events_report import check_sdk, schedule
from halfwords import ENGINES, INPUTS, NAMES, PASSES, ROUNDS, WIDE_SHAPES, modules


ARCHIVE = Path("bench/web/history/halfwords")


def validate(data, shape, hashes, historical=False):
    w, h = WIDE_SHAPES[shape]
    if data["tools"] != {"asc":"Version 0.28.9", "wat2wasm":"1.0.42"}:
        raise ValueError(f"Review {shape} tool versions")
    sources = {str(p): sha256(p.read_bytes()).hexdigest() for p in INPUTS}
    if historical:
        # The two schedules predate the optional relaxed swizzle.
        sources["src/wasm_lanes.s"] = "e8e91ff559816a93c156c632830d2f624d597f281b3db95156e13eac98a4a51c"
    if data["sha256"] != hashes or data["sources"] != sources:
        raise ValueError(f"Changed {shape} inputs")
    if (list(data["engines"]) != ["forward", "reverse"] or
            len(data["affinity"]) != 1 or not isinstance(data["affinity"][0], int) or
            data["conditions"]["acceptance"] != "NOT_RUN" or data["conditions"]["samples"] <= 0):
        raise ValueError(f"Missing {shape} trial metadata")
    for reverse, side in enumerate(("forward", "reverse")):
        engines = data["engines"][side]
        if tuple(engines) != (ENGINES[::-1] if reverse else ENGINES):
            raise ValueError(f"Wrong engine order for {shape} {side}")
        for engine, row in engines.items():
            if (not row["version"] or row["version"] != data["engines"]["forward"][engine]["version"] or
                    (row["width"], row["height"], row["count"], row["passes"]) != (w, h, w*h, PASSES[shape]) or
                    row["verified"] != w*h*len(NAMES)*(ROUNDS+3) or
                    row["order"] != schedule(bool(reverse), NAMES)[:ROUNDS] or
                    list(row["samples"]) != NAMES or
                    any(len(times) != ROUNDS or any(type(v) not in (int, float) or v <= 0 or
                        not isfinite(v) for v in times) for times in row["samples"].values())):
                raise ValueError(f"Invalid {shape} {engine} {side} measurements")


def paired(x, y):
    outcomes = [(a > b) - (a < b) for a, b in zip(x, y, strict=True)]
    return "/".join(str(outcomes.count(v)) for v in (-1, 0, 1))


def rows(data, shape):
    for engine in ENGINES:
        a, b = [order[engine]["samples"] for order in data["engines"].values()]
        pooled = {key:a[key]+b[key] for key in NAMES}
        times = [median(pooled[n])/PASSES[shape] for n in NAMES]
        cells = [shape, engine] + [f"{ms:.5f}" for ms in times]
        cells.extend(paired(pooled[NAMES[0]], pooled[key]) for key in NAMES[1:])
        yield "| " + " | ".join(cells) + " |"


def published():
    folder = ARCHIVE
    records = {s:json.loads((folder / (s+".json")).read_text()) for s in WIDE_SHAPES}
    inputs = records["wide"]["sha256"]
    old = json.loads(Path("bench/web/loops-wide-forward.json").read_text())["modules"]
    digest = sha256(Path("docs/web/ripples-simd.wasm").read_bytes()).hexdigest()
    if (list(inputs) != NAMES or inputs["Copy"] != inputs["Halfwords"] or
            inputs["8ada99d"] != old["Kern SIMD"]["sha256"] or
            inputs["AssemblyScript"] != old["AssemblyScript"]["sha256"] or
            inputs["AS halfwords"] != "d2fdcd658883744264b215e56fe56bf67cf920bebce54e7d992635d4537a2f83" or
            digest != inputs["Halfwords"]):
        raise ValueError("Unexpected matched renderer")
    check_sdk(dict(bytes=2719, functions=3, optimized=9468, no_inlining=8548,
                   sha256=digest), "ripples-simd.wasm")
    output = []
    for name in ("wide", "scene", "odd", "panorama"):
        data = records[name]
        validate(data, name, inputs, historical=True)
        if (data["affinity"] != records["wide"]["affinity"] or
                any(data["engines"]["forward"][k]["version"] !=
                    records["wide"]["engines"]["forward"][k]["version"] for k in ENGINES)):
            raise ValueError(f"Different CPU or runtime for {name}")
        output.extend(rows(data, name))
    text = (folder.parents[1] / "halfwords.md").read_text()
    if "\n".join(output) not in text:
        raise ValueError("Halfword table changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    for key in ("wide", "scene", "odd", "panorama"):
        obj = json.loads((args.input / f"{key}.json").read_text())
        validate(obj, key, hashes, historical=args.input.resolve() == ARCHIVE.resolve())
        print(*rows(obj, key), sep="\n")
