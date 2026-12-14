"""Verify the copy thresholds and scalar row experiment."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from six_report import table
from stack_frames_report import code_rows
from swizzle_report import check_trials, measurements
from tiles import BASE, COPIES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, modules, sources

ARCHIVE = SRC / "history/tiles"
TOOLS = {"wasm2wat":"1.0.42","wat2wasm":"1.0.42"}
DIGESTS = {
    "short": "81ae84850f4cde043c53e3313605ec1fe90802e5bbcfb4068501f479135e6421",
    "strip": "9edf5fd98ac371a770d5ffb0ce21dd61b268843132cbf120bd8e04cfd82d6d55",
    "tall": "cc2e35e4dc13c498f013086f5e7383b77e242a5dd067e36d66e1725a13693e00",
    "tiers": "252297d130b2b42e0fb3c68cb697a33eddb18d4cd70fc308e9f45531028825d2"
}


def identities(hashes):
    prior = json.loads(BASE.read_text())["sha256"]["Slop portable"]
    if tuple(hashes) != NAMES or len(set(hashes.values())) != len(NAMES)-2:
        raise ValueError("Review the tile variants")
    if hashes["Prior"] != prior or any(hashes[copy] != hashes[name] for copy,name in COPIES.items()):
        raise ValueError("Changed tile control or duplicate")


def tables(folder, hashes, inputs):
    identities(hashes)

    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES, shapes=SHAPES, passes=PASSES[shape],
                     tools=TOOLS, orders=ORDERS, rounds=ROUNDS)
        if data["entries"] or tuple(data["sha256"]) != NAMES:
            raise ValueError("Unexpected tile labels or entries")

    times, pairs, summary = [], [], []
    rows = list(measurements(folder, hashes, NAMES, check, shapes=SHAPES))
    for shape, engine, pooled, _ in rows:
        times.append([shape,engine,*(f"{median(pooled[n])/PASSES[shape]:.6f}" for n in NAMES)])
        pairs.append([shape,engine,*(paired(pooled[n],pooled["Prior"]) for n in NAMES[1:])])
    for name in NAMES[1:-2]:
        counts = [0,0,0]
        below = above = lower = 0
        for _, _, pooled, orders in rows:
            a,b,c = (median(pooled[n]) for n in (name, "Prior", "Copy"))
            counts[0 if a < b else 1 if a == b else 2] += 1
            below += a < min(b,c)
            above += a > max(b,c)
            lower += all(median(run[name]) < min(median(run["Prior"]),median(run["Copy"]))
                         for run in orders.values())
        summary.append([name,*map(str, (*counts,below,above,lower))])
    yield table(["Variant","Faster","Equal","Slower","Below both","Above both","Below both every order"],summary)
    yield table(["Frame","Engine",*NAMES],times)
    yield table(["Frame","Engine",*NAMES[1:]],pairs)


def published():
    if set(DIGESTS) != {*SHAPES,"tiers"}:
        raise ValueError("Incomplete tile archive")
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed tile observations for {key}")
    short = json.loads((ARCHIVE / "short.json").read_text())
    doc = (SRC / "tiles.md").read_text()
    hashes = short["sha256"]
    expected = tables(ARCHIVE, hashes, short["sources"])
    if any(t not in doc for t in expected) or "\n".join(code_rows(ARCHIVE,NAMES,hashes)) not in doc:
        raise ValueError("The tile tables changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources()), sep="\n\n")
