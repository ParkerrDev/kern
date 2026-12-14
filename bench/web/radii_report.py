"""Verify the circular distance comparison, code captures and SDK."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from check_halfwords import paired
from events_report import check_sdk
from radii import BASE, COPIES, LANGS, MODES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, modules, sources
from six import versions
from six_report import analyze, table
from stack_frames_report import code_rows
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/radii"
DIGESTS = {
    "scene": "086e225bec0ed95e298b3c4446d4753ee7b4d983d26fe8e12fc914afe3fe48e3",
    "tiers": "8bd22c2ba79877a7d311bdfa2423da7afa765a8d429324e8c5f52c2fb4196d31",
    "wide": "30f31b78e9d23a90c59a3ae40aa3be38be1a6c3572850cfcd5fdbb3472ad77ee"
}


def controls(hashes, entries):
    previous = json.loads(BASE.read_text())
    if tuple(hashes) != NAMES or entries != {"Rust "+m:previous["entries"]["Rust portable"] for m in MODES}:
        raise ValueError("Review the radii entries and order")
    for name in NAMES:
        if name in COPIES:
            expected = hashes[COPIES[name]]
        elif name.endswith(" distance"):
            if hashes[name] == hashes[name.replace(" distance", " lookup")]:
                raise ValueError(f"Unchanged distance build for {name}")
            continue
        else:
            expected = previous["sha256"][name.replace(" lookup", " portable")]
        if hashes[name] != expected:
            raise ValueError(f"Incorrect radii control for {name}")


def changes(rows):
    changes, outcomes, reference = [], [], []
    for shape, engine, pooled, _ in rows:
        times, counts = [], []
        for language in LANGS:
            a,b = (pooled[language+" "+mode] for mode in MODES)
            delta = (median(a)/median(b)-1)*100
            times.append("equal" if median(a)==median(b) else f"{delta:+.2f}%")
            counts.append(paired(a,b))
        changes.append([shape, engine, *times])
        outcomes.append([shape, engine, *counts])
        relaxed = [pooled[language+" relaxed"] for language in ("Slop","Hoisted")]
        reference.append([shape, engine, *(f"{median(t)/PASSES[shape]:.6f}" for t in relaxed),
                          paired(*relaxed), paired(pooled["Slop distance"], relaxed[0])])
    yield table(["Frame","Engine",*LANGS], changes)
    yield table(["Frame","Engine",*LANGS], outcomes)
    yield table(["Frame","Engine","Slop relaxed","Hoisted relaxed","Slop vs hoisted","Distance vs Slop relaxed"],
                reference)


def tables(folder, hashes, inputs, tools, entries):
    controls(hashes, entries)

    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES, shapes=SHAPES, passes=PASSES[shape],
                     tools=tools, rounds=ROUNDS, orders=ORDERS)
        if tuple(data["sha256"]) != NAMES or data["entries"] != entries:
            raise ValueError(f"Review {shape} module order or entries")

    rows = list(measurements(folder, hashes, NAMES, check, shapes=SHAPES))
    summary, uncertainty, details = [], [], []
    for mode in MODES:
        scores, variation, times, pairs = analyze(mode, rows, passes=PASSES)
        summary.extend(scores)
        uncertainty.append(variation)
        details.extend((times, pairs))
    yield table(["Method","Peer","Slop faster","Equal","Slop slower"], summary)
    yield table(["Method","Same result in all four orders","Gap no larger than copy spread"], uncertainty)
    yield from changes(rows)
    yield from details


def published():
    if set(DIGESTS) != {*SHAPES, "tiers"}:
        raise ValueError("Incomplete radii archive")
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed radii observations for {key}")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    hashes = scene["sha256"]
    doc = (SRC / "radii.md").read_text()
    expected = tables(ARCHIVE, hashes, scene["sources"], scene["tools"], scene["entries"])
    if any(item not in doc for item in expected) or "\n".join(code_rows(ARCHIVE, NAMES, hashes)) not in doc:
        raise ValueError("The radii comparison tables changed")
    if sha256(Path("docs/web/ripples-simd.wasm").read_bytes()).hexdigest() != hashes["Slop distance"]:
        raise ValueError("The web demo differs from the timed portable renderer")
    check_sdk(dict(bytes=2570, functions=3, optimized=8864, no_inlining=7920,
                   sha256=hashes["Slop distance"]), "ripples-simd.wasm")
    check_sdk(dict(bytes=2583, functions=3, optimized=8880, no_inlining=7920,
                   sha256=hashes["Slop relaxed"]), "ripples-relaxed.wasm")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes, entries = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources(), versions(), entries), sep="\n\n")
