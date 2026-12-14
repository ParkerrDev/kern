"""Verify the constant suffix probes before comparing generated code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from fills import BASE, NAMES, ORDINALS, PASSES, ROUNDS, SHAPES, SRC, modules, sources
from six_report import table
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/fills"
DIGESTS = {
    "edge": "14d48975f7b65fc936f215e3bd00af96dc5dcaa4a96376168e0060dff12e1d95",
    "odd": "b7069336f40ef4057e732fc3862c2ffed91ad8ef857623b37bb68810029d15ca",
    "panorama": "fecaff3d2d183a42b7f78c6ebb8bcbe33cdc3de023e9b03ee2f78fdb87584142"
}
TOOLS = {"wasm2wat":"1.0.42","wat2wasm":"1.0.42"}


def tables(folder, hashes, inputs):
    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES, shapes=SHAPES, passes=PASSES[shape],
                     tools=TOOLS, orders=ORDINALS, rounds=ROUNDS)
        if data["entries"] or tuple(data["sha256"]) != NAMES:
            raise ValueError("Unexpected probe labels or entries")

    original = json.loads(BASE.read_text())["sha256"]["Slop relaxed"]
    if hashes["Copy"] != original or hashes["Prior"] != original or len(set(hashes.values())) != len(NAMES)-1:
        raise ValueError("Check the two identical controls and the eight alternatives")
    times, pairs = [], []
    for shape, engine, pooled, _ in measurements(folder, hashes, NAMES, check, shapes=SHAPES):
        times.append([shape, engine, *(f"{median(pooled[n])/PASSES[shape]:.6f}" for n in NAMES)])
        pairs.append([shape, engine, *(paired(pooled[n],pooled["Prior"]) for n in NAMES[1:])])
    yield table(["Frame","Engine",*NAMES],times)
    yield table(["Frame","Engine",*NAMES[1:]],pairs)


def published():
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed fill observations for {key}")
    trial = json.loads((ARCHIVE / "edge.json").read_text())
    doc = (SRC / "fills.md").read_text()
    if any(t not in doc for t in tables(ARCHIVE, trial["sha256"], trial["sources"])):
        raise ValueError("The fill probe tables changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources()), sep="\n\n")
