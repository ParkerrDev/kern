"""Compare the paired reduction in Kern and Clang with mirrored timing slots."""
import argparse
import json
import os
import platform
from pathlib import Path

from bench import measure
from build import OUT, SRC, run
from count import DIR, encoded, isolate
from counter_memory import identity, prepare, sources

PEERS = ("Kern SIMD", "C aligned", "AssemblyScript SIMD", "C paired", "C++ paired")
ORDERS = {"forward": PEERS, "backward": PEERS[::-1]}
ENGINES = ("node", "chromium", "firefox", "webkit")
ROUNDS = 21


def fingerprints():
    return {**sources(), **{name: identity((SRC / name).read_bytes())["sha256"]
                            for name in ("count_matched.c", "count_matched.py", "count_edges.mjs")}}


def controls():
    versions = {}
    for label, compiler, mode in (("C paired", "clang", "c"), ("C++ paired", "clang++", "c++")):
        obj = DIR / f"{label}.o"
        versions[compiler] = run(compiler, "--version").splitlines()[0]
        run(compiler, "-x", mode, "--target=wasm32", "-ffreestanding", "-msimd128", "-O3",
            "-c", SRC / "count_matched.c", "-o", obj)
        run("wasm-ld", "--no-entry", "--strip-all", "--export=paired", obj, "-o", obj.with_suffix(".wasm"))
        isolate(label, label, "paired")
    versions["wasm-ld"] = run("wasm-ld", "--version")
    return versions


def prepare_study():
    versions = controls()
    drivers, peers = {}, {}
    for label in PEERS:
        path = DIR / f"{label}.driver.wasm"
        raw, drivers[label] = prepare(path)
        peers[label] = dict(driver=encoded(raw), original=encoded(path.read_bytes()), export="count")
    if drivers["C paired"] != drivers["C++ paired"]:
        raise ValueError("Expected the same Clang code for the two timing controls")
    run("node", SRC / "count_edges.mjs", *(DIR / f"{n}.driver.input.wasm" for n in PEERS),
        DIR / "C paired.wasm", DIR / "C++ paired.wasm")
    return versions, drivers, peers


def study():
    versions, drivers, peers = prepare_study()
    engines = {}
    for i, name in enumerate(ENGINES):
        trials = engines[name] = {}
        for order in list(ORDERS)[::1 if i % 2 == 0 else -1]:
            group = {n: peers[n] for n in ORDERS[order]}
            trials[order] = {}
            for mode in ("fixed", "rotating"):
                args = dict(peers=group, layout="common", vary=mode == "rotating", rounds=ROUNDS)
                trials[order][mode] = measure(name, args, "count.js")
            print(name, order, flush=True)
    return dict(machine=platform.machine(), system=platform.system(), versions=versions, drivers=drivers,
                engines=engines, sources=fingerprints(), affinity=sorted(os.sched_getaffinity(0)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=OUT / "count-matched.json")
    args = cli.parse_args()
    args.output.write_text(json.dumps(study(), separators=(",", ":")) + "\n")
