"""Compile and retest the same row programs with two Slop compilers and five peers."""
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
import vector_probes as probes
import vector_split as split

HERE = probes.HERE / "compiled"
REPEAT = probes.HERE / "repeat"
NAMES = peers.NAMES
MODES = {**probes.MODES, "wide":(127,384), "three":(0,48), "five":(0,80),
         "seven":(0,112), "upper":(63,64)}
ROUNDS = 13
SELECTED = "Wide"


def sources():
    return {**peers.sources(), **split.sources(),
            "vector_runs.py":identity((SRC / "vector_runs.py").read_bytes())}


def controls(data):
    reference = json.loads(probes.ARCHIVE.read_text())
    for name in NAMES:
        old = "Slop" if name == "Prior" else name
        for k in ("original","modules"):
            if name in ("Slop","Copy"):
                if data[k][name] != data[k]["Slop"]:
                    raise ValueError("Changed Slop copy")
            elif data[k][name] != reference[k][old]:
                raise ValueError(f"Changed {name} {k}")


def build():
    HERE.mkdir(parents=True,exist_ok=True)
    saved = p.HERE, peers.HERE, records_native.HERE
    _, expected = split.variants()
    try:
        p.HERE = peers.HERE = records_native.HERE = HERE
        specs, files = {}, {}
        for name, symbol in peers.build_peers().items():
            files[name], specs[name] = peers.peer(name,symbol)
        for name, exe in (("Slop","./slop"),("Copy","./slop"),("Prior",probes.OLD)):
            batch, leaf = p.compile_slop(exe,name)
            files[name], specs[name], result = p.slop(name,batch,leaf)
            if batch != result:
                raise ValueError("Changed Slop loop")
        if specs["Slop"] != expected[SELECTED]:
            raise ValueError("Compiler differs from probe")
        modules = {n:specs[n] for n in NAMES}
        originals = {n:identity((HERE / (n+".wasm")).read_bytes()) for n in NAMES}
        record = dict(baseline=probes.BASE, versions=peers.compilers(), machine=platform.machine(),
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
