"""Verify the five repeated-row trials and the two live SDK renderers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from events_report import check_sdk
from repeated import BASE, MODES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, modules, sources
from six import COPIES, versions
from six_report import analyze, table
from stack_frames_report import code_rows
from suffix_report import previous
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/repeated"
DIGESTS = {
    "first": "971c338301a3fa101de9adc821a9b837da9ffc1e487a0f6136984387b451f72e",
    "scene": "e14225557d2d2e74658710b24aaa89c0d5d41202dd1055fe2533aca60fd206b5",
    "strip": "226969123065ff6ec90f1a8e80dd16243a67ebeddba646442d201ffa291b4aa1",
    "tall": "f254ae09c0fd71e1d543b9dfa85dda82036177420e1cbae7f4586663ae0095ea",
    "tiers": "fe0f17d2c081d5cc9e4cc8948a8a2cbf40a492972e42975e08b32623717e59ca",
    "wide": "fc68fcdea0a12255754b64e3e107341e6425494edcd50de1736c63edb5cee78c"
}


def controls(hashes, entries):
    old = json.loads(BASE.read_text())["sha256"]
    relaxed = json.loads((SRC / "history/suffix/scene.json").read_text())["sha256"]
    if tuple(hashes) != NAMES or set(entries) != {"Rust "+m for m in MODES} or not all(entries.values()):
        raise ValueError("Review the repeated-row labels and Rust functions")
    for mode, prior in (("portable","distance"), ("relaxed","relaxed")):
        if hashes["Prior "+mode] != old["Slop "+prior]:
            raise ValueError(f"Changed {mode} SDK control")
        for language in ("Slop","C","C++","Zig","Rust","AssemblyScript","Hoisted"):
            baseline = relaxed if mode == "relaxed" else old
            if hashes[language+" "+mode] == baseline[language+" "+prior]:
                raise ValueError(f"Unchanged {mode} implementation for {language}")
    if any(hashes[copy] != hashes[original] for copy,original in COPIES.items()):
        raise ValueError("Changed repeated-row copy")


def tables(folder, hashes, inputs, tools, entries):
    controls(hashes, entries)

    def check(data, shape, digests):
        check_trials(data, shape, digests, inputs, NAMES, shapes=SHAPES, passes=PASSES[shape],
                     tools=tools, rounds=ROUNDS, orders=ORDERS)
        if tuple(data["sha256"]) != NAMES or data["entries"] != entries:
            raise ValueError(f"Review {shape} module order or entries")

    rows = list(measurements(folder, hashes, NAMES, check, shapes=SHAPES))
    changes, summary, uncertainty, details = [], [], [], []
    for mode in MODES:
        for label,subset in (("No copies", [r for r in rows if SHAPES[r[0]][1] <= 1024]),
                             ("Copies", [r for r in rows if SHAPES[r[0]][1] > 1024])):
            score, _ = previous(mode,subset,counts=PASSES)
            changes.append([label,*score])
        score, change = previous(mode,rows,counts=PASSES)
        changes.append(["All",*score])
        scores, variation, times, pairs = analyze(mode, rows, passes=PASSES)
        summary.extend(scores)
        uncertainty.append(variation)
        details.extend((change, times, pairs))
    yield table(["Frames","SIMD","Faster","Equal","Slower","Stable","Within copy spread"], changes)
    yield table(["SIMD","Peer","Slop faster","Equal","Slop slower"], summary)
    yield table(["SIMD","Same result in all four orders","Gap no larger than copy spread"], uncertainty)
    yield from details


def published():
    if set(DIGESTS) != {*SHAPES,"tiers"}:
        raise ValueError("Incomplete repeated-row archive")
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed repeated-row observations for {key}")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    doc = (SRC / "repeated.md").read_text()
    hashes = scene["sha256"]
    expected = tables(ARCHIVE, hashes, scene["sources"], scene["tools"], scene["entries"])
    if any(t not in doc for t in expected) or "\n".join(code_rows(ARCHIVE,NAMES,hashes)) not in doc:
        raise ValueError("The repeated-row tables changed")
    if sha256(Path("docs/web/ripples-simd.wasm").read_bytes()).hexdigest() != hashes["Slop portable"]:
        raise ValueError("The web demo differs from the timed portable renderer")
    check_sdk(dict(bytes=2666, functions=3, optimized=9320, no_inlining=8332,
                   sha256=hashes["Slop portable"]), "ripples-simd.wasm")
    check_sdk(dict(bytes=2679, functions=3, optimized=9336, no_inlining=8396,
                   sha256=hashes["Slop relaxed"]), "ripples-relaxed.wasm")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes, entries = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources(), versions(), entries), sep="\n\n")
