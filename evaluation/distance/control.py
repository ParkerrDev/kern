"""Compare two edit-distance methods using the binaries from the full field."""

import json
import math
import os
import random
import subprocess
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from statistics import median

from .inputs import OUT, SRC, digest, expected, fetch

FIELD = Path("bench/distance-field.json")
REPORT = Path("bench/distance-control.json")
KEYS = ("asm", "row", "c", "kern")
SOURCE = SRC / "distance.kn"
BUILD = ["./kern", "build", str(SOURCE), "--io", "--opt", "-o", str(OUT / "field-row")]
SEED = 20261216
ROUNDS = 12


def schedule():
    """One warmup, then complete cycles balanced for position and preceding program."""
    rng = random.Random(SEED)
    yield rng.sample(KEYS, 4)
    for _ in range(ROUNDS // 4):
        names = rng.sample(KEYS, 4)
        for offset in rng.sample(range(4), 4):
            yield [names[(offset + i) % 4] for i in (0, 1, 3, 2)]


def work(lengths):
    cells = blocks = 0
    for m, n in combinations(lengths, 2):
        cells += m * n
        blocks += min((m + 63) // 64 * n, (n + 63) // 64 * m)
    return cells, blocks


def collect():
    from .run import run_case

    raw = FIELD.read_bytes()
    field = json.loads(raw)
    cases = field["cases"]
    if digest(Path("kern").read_bytes()) != cases["kern"]["version"]:
        raise ValueError("Rebuild the field with this compiler first")
    commands = {k: cases[k]["run"] for k in KEYS if k != "row"}
    for key, command in commands.items():
        if digest(Path(command[0]).read_bytes()) != cases[key]["binary"]:
            raise ValueError(f"Changed field image {key}")
    subprocess.run(BUILD, check=True)
    commands["row"] = [BUILD[-1]]
    data = {
        "field": digest(raw),
        "seed": SEED,
        "rounds": ROUNDS,
        "build": BUILD,
        "source": digest(SOURCE.read_bytes()),
        "binary": digest(Path(BUILD[-1]).read_bytes()),
        "started": datetime.now(timezone.utc).isoformat(),
        "lists": {},
    }
    os.sched_setaffinity(0, {field["cpu"]})
    for file, fixture in field["fixtures"].items():
        words = fetch(file).split()
        answer = expected(words)
        if digest(answer) != fixture["output"]:
            raise ValueError("Field output changed")
        blocks = []
        for order in schedule():
            blocks.append({k: run_case(commands[k], words, answer) for k in order})
        data["lists"][file] = {
            "lengths": list(map(len, words)),
            "output": digest(answer),
            "blocks": blocks,
        }
    data["finished"] = datetime.now(timezone.utc).isoformat()
    print(summarize(data, raw))
    REPORT.write_text(json.dumps(data, indent=2) + "\n")


def summarize(data, raw):
    field = json.loads(raw)
    if (
        data["field"] != digest(raw)
        or data["seed"] != SEED
        or data["rounds"] != ROUNDS
        or data["build"] != BUILD
        or data["source"] != digest(SOURCE.read_bytes())
        or data["lists"].keys() != field["fixtures"].keys()
        or datetime.fromisoformat(data["finished"])
        <= datetime.fromisoformat(data["started"])
    ):
        raise ValueError("Stale distance controls")
    result = {"rounds": ROUNDS, "date": data["finished"][:10]}
    for size, file in (("large", "input.txt"), ("small", "levenshtein-words.txt")):
        row = data["lists"][file]
        fixture = field["fixtures"][file]
        if (
            row["output"] != fixture["output"]
            or len(row["lengths"]) != fixture["words"]
            or not all(type(n) is int and 0 < n <= 1024 for n in row["lengths"])
        ):
            raise ValueError("Invalid control input or output")
        for block, order in zip(row["blocks"], schedule(), strict=True):
            if list(block) != order or any(
                not math.isfinite(b["ms"]) or b["ms"] <= 0 for b in block.values()
            ):
                raise ValueError("Invalid control block")
        timed = row["blocks"][1:]
        cells, blocks = work(row["lengths"])
        result[size] = {
            "cells": cells,
            "blocks": blocks,
            "ms": {k: median(b[k]["ms"] for b in timed) for k in KEYS},
        }
    return result


if __name__ == "__main__":
    collect()
