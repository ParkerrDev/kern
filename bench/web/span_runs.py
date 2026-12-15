"""Compile and retest the same row programs with three Slop compilers."""
import argparse
import json
import os
import platform

from build import SRC
from count import encoded
from counter_memory import identity
import records_native
import scan_build as peers
import scan_probes as p
import span_probes as spans
import span_packed as packed

HERE = spans.HERE / "compiled"
REPEAT = spans.HERE / "repeat"
NAMES = ("Slop","Rust","C","Prior","Base","AssemblyScript","C++","Zig","Copy")
MODES = {**spans.MODES, "block":(127,1920)}
ROUNDS = 13
SELECTED = "All"


def sources():
    return {**peers.sources(), **packed.sources(),
            "span_runs.py":identity((SRC / "span_runs.py").read_bytes())}


def controls(data):
    reference = json.loads(spans.ARCHIVE.read_text())
    for name in NAMES:
        old = {"Base":"Prior","Prior":"Slop"}.get(name,name)
        for k in ("original","modules"):
            if name in ("Slop","Copy"):
                if data[k][name] != data[k]["Slop"]:
                    raise ValueError("Changed Slop copy")
            elif data[k][name] != reference[k][old]:
                raise ValueError(f"Changed {name} {k}")


def build():
    HERE.mkdir(parents=True,exist_ok=True)
    saved = p.HERE, peers.HERE, records_native.HERE
    _, expected = packed.variants()
    try:
        p.HERE = peers.HERE = records_native.HERE = HERE
        specs, files = {}, {}
        for name, symbol in peers.build_peers().items():
            files[name], specs[name] = peers.peer(name,symbol)
        for name, exe in (("Slop","./slop"),("Copy","./slop"),("Prior",spans.OLD),("Base",p.OLD)):
            batch, leaf = p.compile_slop(exe,name)
            files[name], specs[name], result = p.slop(name,batch,leaf)
            if batch != result:
                raise ValueError("Changed Slop loop")
        if specs["Slop"] != expected[SELECTED]:
            raise ValueError("Compiler differs from probe")
        modules = {n:specs[n] for n in NAMES}
        originals = {n:identity((HERE / (n+".wasm")).read_bytes()) for n in NAMES}
        record = dict(baseline=spans.BASE, versions=peers.compilers(), machine=platform.machine(),
                      sources=sources(), original=originals, modules=modules)
        controls(record)
        record["native"] = {n:records_native.inspect(n,spec) for n,spec in modules.items()}
        (HERE / "builds.json").write_text(json.dumps(record,indent=2)+"\n")
        return {n:files[n] for n in NAMES}, modules
    finally:
        p.HERE, peers.HERE, records_native.HERE = saved


def replay():
    build = json.loads((HERE / "builds.json").read_text())
    sample = json.loads((HERE / "runs.json").read_text())
    controls(build)
    if (sample["sources"] != sources() or build["sources"] != sources()
            or sample["modules"] != build["modules"] or list(build["modules"]) != list(NAMES)):
        raise ValueError("Changed build or sample")
    files = {}
    for name, spec in build["modules"].items():
        raw = (HERE / (name+".driver.wasm")).read_bytes()
        if identity(raw) != spec["driver"]:
            raise ValueError(f"Changed {name} driver")
        files[name] = encoded(raw)
    return files, build["modules"]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--repeat", action="store_true", help="reuse the measured binaries in another run")
    args = cli.parse_args()
    files, specs = replay() if args.repeat else build()
    print(*files, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        folder = REPEAT if args.repeat else HERE
        folder.mkdir(parents=True,exist_ok=True)
        p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)
