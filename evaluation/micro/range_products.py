"""Rebuild signed remainder products in paired fresh compiler processes."""
import argparse
import json
import os
from pathlib import Path
from random import Random
import subprocess
import tempfile

from . import ROOT, digest
from ..contract import require
from ..stats.timings import ratios

ARCHIVE = ROOT/"history/range_products.json"
SHA = "8ada3408d83e56b9d3c7685d437e7d1ce09328c25b771af8a2739c4399c08996"
IMAGES = {
    "./previous": "3a64857f690477b621450fcd30a0a4551f33f95f18b07f5736d45644e2e65840",
    "./kern": "d8298f062267e2f53842f639a4d28c1e91aa367e05d6afd091f829deb7e4cb15",
}
SEED, WARM, BLOCKS = 693062, 2, 31
MIN, MAX = -2**63, 2**63-1
SAMPLES = (MIN, -17229, -1, 0, 1, 17229, 999001, 5*10**11+1, MAX)


def schedule(cases):
    rng = Random(SEED)
    for _ in range(WARM+BLOCKS):
        yield {key: rng.sample(list(IMAGES), 2) for key in rng.sample(list(cases), len(cases))}


def source(body, count):
    functions = "".join(f"fn f{i}(d)={body}\n" for i in range(count-1))
    return functions + f"fn main(d)={body}\n"


def expected(key, d):
    v = min(10**6, max(d, 1))
    z = 10**12 % v
    return dict(positive=z*7+1, negative=z*7-3, compound=z*24+5, single=z*7+1, zero=7,
                mixed=z*min(27, max(d, -11))-4, oneMixed=z*min(27, max(d, -11))-4,
                negativeRange=-z*min(-1, max(-15, d))+9, across=z*min(9, max(d, -5))*min(4, max(d, -19))+7,
                tightMixed=z*min(7, max(d, -7))+MAX-7*999743, variable=z*min(7, v)+1,
                retry=z*7+MAX-7*999743, additive=z+1, control=v*7+1)[key]


def load():
    raw = ARCHIVE.read_bytes()
    require(digest(raw) == SHA, "changed range product archive")
    return json.loads(raw)


def analyze(data):
    cases = data["inputs"]
    require(data["acceptance"] == "NOT_RUN" and data["seed"] == SEED and data["rounds"] == BLOCKS
            and data["warmup"] == WARM and len(cases) == 14 and cases.keys() == data["outputs"].keys(),
            "changed range product design")
    family = {key+"/"+unit: [] for key in cases for unit in ("wall_ms", "cpu_ms", "peak_kib")}
    for i, (order, block) in enumerate(zip(schedule(cases), data["blocks"], strict=True)):
        require(list(order) == list(block), "changed case order")
        for key, pair in block.items():
            require(list(pair) == order[key], "changed compiler order")
            for j, unit in enumerate(("wall_ms", "cpu_ms", "peak_kib")):
                a, b = pair["./kern"][j], pair["./previous"][j]
                require(a > 0 and b > 0, "invalid build measurement")
                if i >= WARM:
                    family[key+"/"+unit].append(dict(block=str(i), candidate=a, baseline=b,
                        first="candidate" if order[key][0] == "./kern" else "baseline",
                        candidate_ok=True, baseline_ok=True))
    return ratios(family, list(family), False)


def rebuild(folder, ref):
    # DWARF contains absolute paths. Compare loaded compiler bytes separately.
    for tool, sha in IMAGES.items():
        subprocess.run(["objcopy", "-O", "binary", tool, folder/"image"], check=True)
        require(digest((folder/"image").read_bytes()) == sha, "wrong compiler image")
    pins = {p: digest(Path(p).read_bytes()) for p in ref["pins"]}
    for path in ("build/measure", ".venv/bin/z3"):
        require(pins[path] == ref["pins"][path], "wrong timer or solver")
    blocks = []
    src, out = folder/"range.kn", folder/"range.exe"
    for order in schedule(ref["inputs"]):
        block = {}
        for key, tools in order.items():
            src.write_text(source(*ref["inputs"][key]))
            block[key] = {}
            for tool in tools:
                out.unlink(missing_ok=True)
                trial = subprocess.run(["build/measure", tool, "build", src, "-o", out],
                                       capture_output=True, timeout=10, check=True)
                require(not trial.stdout and digest(out.read_bytes()) == ref["outputs"][key],
                        "changed program image")
                wall, cpu, rss = trial.stderr.split()
                block[key][tool] = [float(wall), float(cpu), int(rss)]
                if not blocks:
                    for x in SAMPLES:
                        result = subprocess.check_output([out, str(x)], timeout=2)
                        require(result == f"{expected(key, x)}\n".encode(), "wrong program result")
        blocks.append(block)
    require(all(digest(Path(p).read_bytes()) == sha for p, sha in pins.items()), "tool changed")
    return {**ref, "blocks": blocks, "cpu": next(iter(os.sched_getaffinity(0))),
            "pins": pins, "observation": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=Path, help="run in a prepared directory and save fresh samples")
    args = parser.parse_args()
    data = load()
    if args.repeat:
        require(len(os.sched_getaffinity(0)) == 1 and not args.repeat.exists(), "pin one CPU and use a fresh path")
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            data = rebuild(Path(tmp), data)
        with args.repeat.open("x") as stream:
            json.dump(data, stream, separators=(",", ":"))
    print(json.dumps(analyze(data), indent=2))
