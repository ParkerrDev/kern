"""Validate the signed and relaxed cache loop observations."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from groups import BASE, MODES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, VARIANTS, modules, sources
from six_report import table
from stack_frames_report import code_rows
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/groups"
TOOLS = {"wasm2wat":"1.0.42","wat2wasm":"1.0.42"}
DIGESTS = {
    "scene": "f653477007042edf019931f5fedd571fe3a822ef46b363928ce83fcc26979f72",
    "tiers": "28a6900a24e9707f39ddf3dce465a2bf77f81d61bccc2c6dd670ccfa7887de9f",
    "wide": "7b0f7b6d8fd1e72505d91dc31c4da7c2f398e0bd4dfc6ba13e09ea82bf38fefa"
}


def identities(hashes):
    old = json.loads(BASE.read_text())["sha256"]
    if tuple(hashes) != NAMES or len(set(hashes.values())) != len(NAMES)-2:
        raise ValueError("Review the cache loop variants")
    for mode, label in (("portable","Slop distance"), ("relaxed","Slop relaxed")):
        for control in ("Prior", "Copy"):
            if hashes[control+" "+mode] != old[label]:
                raise ValueError(f"Changed {mode} {control} since 8a276e7")


def tables(folder, hashes, inputs):
    identities(hashes)
    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES, shapes=SHAPES, passes=PASSES[shape],
                     tools=TOOLS, orders=ORDERS, rounds=ROUNDS)
        if data["entries"] or tuple(data["sha256"]) != NAMES:
            raise ValueError("Unexpected cache loop labels or entries")

    times, pairs, summary = [], [], []
    rows = list(measurements(folder, hashes, NAMES, check, shapes=SHAPES))
    variants = (*VARIANTS, "Copy")
    for mode in MODES:
        names = [v+" "+mode for v in variants]
        for shape, engine, pooled, _ in rows:
            times.append([mode,shape,engine,*(f"{median(pooled[n])/PASSES[shape]:.6f}" for n in names)])
            pairs.append([mode,shape,engine,*(paired(pooled[n],pooled[names[0]]) for n in names[1:])])
        for variant, name in zip(variants[1:-1], names[1:-1], strict=True):
            counts = [0,0,0]
            below = above = lower = 0
            for _, _, pooled, orders in rows:
                a,b,c = (median(pooled[n]) for n in (name, names[0], names[-1]))
                counts[0 if a < b else 1 if a == b else 2] += 1
                below += a < min(b,c)
                above += a > max(b,c)
                lower += all(median(run[name]) < min(median(run[names[0]]),median(run[names[-1]]))
                             for run in orders.values())
            summary.append([mode,variant,*map(str, (*counts,below,above,lower))])
    yield table(["Mode","Variant","Faster","Equal","Slower","Below both","Above both","Below both every order"],summary)
    yield table(["Mode","Frame","Engine",*variants],times)
    yield table(["Mode","Frame","Engine",*variants[1:]],pairs)


def published():
    if set(DIGESTS) != {*SHAPES,"tiers"}:
        raise ValueError("Incomplete cache loop archive")
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed cache loop observations for {key}")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    doc = (SRC / "groups.md").read_text()
    hashes = scene["sha256"]
    expected = tables(ARCHIVE, hashes, scene["sources"])
    if any(t not in doc for t in expected) or "\n".join(code_rows(ARCHIVE,NAMES,hashes)) not in doc:
        raise ValueError("The cache loop tables changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources()), sep="\n\n")
