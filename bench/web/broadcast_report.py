"""Verify the six broadcast trials and the two live SDK renderers."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from events_report import check_sdk
from broadcast import BASE, MODES, NAMES, ORDERS, PASSES, ROUNDS, SHAPES, SRC, modules, sources
from six import COPIES, LANGS, versions
from six_report import analyze, table
from stack_frames_report import code_rows
from suffix_report import previous
from swizzle_report import check_trials, measurements

ARCHIVE = SRC / "history/broadcast"
DIGESTS = {
    "first": "5913766e7f4c8b9c3944372483e5ebcfd35500031166cb8fc90813c88951cd07",
    "scene": "f9db14ae75b66b415cc9ce49a25ca8c731cadfc176f0b3347e43ccfecb3cf2e1",
    "short": "3d745cc47d76b77ed47514187593c9784d64ca821bb8a0339bcb5f20ffee350c",
    "strip": "edee65ce2e0cc94a0d12001983515ea0f04506f3b834df91a649dda2fc15d987",
    "tall": "261246484b02e3c5eb9a0166abd9e84974533fb4f245ffeceacd84b793639184",
    "tiers": "a5b743c6c850bb7cf42bce6d6d66d13404f9e427ac28b749e059f59a1233c38d",
    "wide": "07f84ff4114c27e4c704796b35679fd5115c14cecb7dc0a86ace3cf24d7a25b5"
}


def controls(hashes, entries):
    old = json.loads(BASE.read_text())
    if tuple(hashes) != NAMES or entries != old["entries"]:
        raise ValueError("Review broadcast labels and Rust entry points")
    for mode in MODES:
        current = "Slop "+mode
        prior = "Prior "+mode
        if hashes[prior] != old["sha256"][current] or hashes[current] == hashes[prior]:
            raise ValueError(f"Changed control or unchanged build in {mode}")
        for language in ("C","C++","Zig","Rust","AssemblyScript","Hoisted"):
            name = language+" "+mode
            if hashes[name] != old["sha256"][name]:
                raise ValueError(f"Changed peer {name}")
    if any(hashes[copy] != hashes[original] for copy,original in COPIES.items()):
        raise ValueError("Changed broadcast copy")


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
        for shape in SHAPES:
            subset = [r for r in rows if r[0] == shape]
            score, _ = previous(mode,subset,counts=PASSES)
            changes.append([shape,*score])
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


# The first two affected records captured a temporary spelling of
# assembler macro arguments. Keep the originals and their source diff.
INITIAL = {
    "parameters.diff":"b943734db63f60b98ec1ec1e741a0810e2d166361364b51d0b624a768d12a842",
    "wide.json":"e77914bc60afcd0414a8eaf76a0bac44a7ca554a1c6edb0fcc4246666c55b2de",
    "first.json":"d724d184648a8508c0119aaac4f64c56e2164d6d6d9bba86976c1d9a1d540872",
}


def initial_table(reference):
    folder = ARCHIVE / "initial"
    for name, digest in INITIAL.items():
        if sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed initial broadcast file {name}")
    inputs = {**reference["sources"],
              "src/wasm_simd.s":"6ff0a58d8260ed12861c17b537e649c474cf39edd56a6ea17c091d0eb0d4d13f"}
    shapes = {name:SHAPES[name] for name in ("wide","first")}

    def check(data, shape, hashes):
        check_trials(data, shape, hashes, inputs, NAMES, shapes=shapes, passes=PASSES[shape],
                     tools=reference["tools"], rounds=ROUNDS, orders=ORDERS)
        if data["entries"] != reference["entries"] or data["affinity"] != reference["affinity"]:
            raise ValueError("Changed initial entries or CPU")

    values = []
    for shape, engine, pooled, _ in measurements(folder, reference["sha256"], NAMES, check, shapes=shapes):
        for mode in MODES:
            def time(name):
                return median(pooled[name+" "+mode])/PASSES[shape]
            elapsed = [time("Prior"),time("Slop"),min(map(time,LANGS[1:])),time("Hoisted"),time("Copy")]
            values.append([shape,engine,mode,*(f"{v:.6f}" for v in elapsed)])
    return table(["Frame","Engine","SIMD","Prior","Slop","Fastest source","Hoisted AS","Copy"],values)


def published():
    if set(DIGESTS) != {*SHAPES,"tiers"}:
        raise ValueError("Incomplete broadcast archive")
    for key, digest in DIGESTS.items():
        if sha256((ARCHIVE / (key+".json")).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Changed broadcast observations for {key}")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    doc = (SRC / "broadcast.md").read_text()
    hashes = scene["sha256"]
    expected = tables(ARCHIVE, hashes, scene["sources"], scene["tools"], scene["entries"])
    if any(t not in doc for t in expected) or "\n".join(code_rows(ARCHIVE,NAMES,hashes)) not in doc:
        raise ValueError("The broadcast tables changed")
    if initial_table(scene) not in doc:
        raise ValueError("The initial broadcast table changed")
    if sha256(Path("docs/web/ripples-simd.wasm").read_bytes()).hexdigest() != hashes["Slop portable"]:
        raise ValueError("The web demo differs from the timed portable renderer")
    tiers = json.loads((ARCHIVE / "tiers.json").read_text())["modules"]
    for mode, suffix, no_inlining in (("portable","simd",7876), ("relaxed","relaxed",7940)):
        row = tiers["Slop "+mode]
        check_sdk(dict(bytes=row["bytes"], functions=3, optimized=row["turbofan"], no_inlining=no_inlining,
                       sha256=row["sha256"]), f"ripples-{suffix}.wasm")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes, entries = modules()
    if args.input.resolve() == ARCHIVE.resolve():
        published()
    print(*tables(args.input, hashes, sources(), versions(), entries), sep="\n\n")
