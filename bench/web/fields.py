"""Rebuild six counters and compare against the SDK from 5c3fc81."""
import argparse
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
from zipfile import ZipFile

from bench import measure
from build import OUT, SRC, run
import count
import count_matched
from counter_memory import identity, prepare
import field_runs
import records
import records_native
import short_counts
import short_groups
import short_tail

HERE = OUT / "fields"
NAMES = ("Prior", "C", "AssemblyScript", "Slop", "C++", "Zig", "Rust", "Copy")
ROUNDS = 11
LONG = ("fixed", "rotating")
TARGET = "Split"
SDK = ("count-vector.wasm", "linecount-chunks-vector.wasm")


def sources():
    result = {**short_groups.sources(), **{str(p):identity(Path(p).read_bytes()) for p in records.sources()}}
    for f in ("fields.py", "count.py", "count.kn", "count.js", "count_matched.py",
              "count_edges.mjs", "records_native.py"):
        result[str(SRC / f)] = identity((SRC / f).read_bytes())
    return result


def sdk(path):
    with ZipFile(path) as archive:
        return {f:identity(archive.read("slop-web/"+f)) for f in SDK}


def build():
    HERE.mkdir(parents=True, exist_ok=True)
    records.HERE.mkdir(parents=True, exist_ok=True)
    count.build_counters()
    count_matched.prepare_study()
    previous = count.DIR / "Prior.wasm"
    previous.write_bytes(short_counts.prior())
    count.isolate("Prior", "Prior", "run")
    prepare(count.DIR / "Prior.driver.wasm")
    _, variants = short_groups.modules()
    old = json.loads(short_counts.PRIOR.read_text())["modules"]
    mapping = dict(zip(("Slop", *records.NAMES[1:]), records.VARIABLE, strict=True))
    mapping.update(Prior="Prior", Copy=mapping["Slop"])
    files, specs, long = {}, {}, {}
    for name in NAMES:
        original = count.DIR / (mapping[name]+".driver.wasm")
        common = original.with_suffix(".input.wasm")
        files[name], specs[name] = records.driver(name+" variable", common, dynamic=True)
        key = "Kern" if name == "Prior" else name
        if name not in ("Slop", "Copy") and specs[name] != old[key+" variable"]:
            raise ValueError(f"Changed reference driver for {name}")
        long[name] = dict(driver=count.encoded(common.read_bytes()),
                          original=count.encoded(original.read_bytes()), export="count")
    if specs["Slop"] != specs["Copy"] or specs["Slop"]["driver"] != variants[TARGET]["driver"]:
        raise ValueError("The compiler must reproduce the selected instructions")
    current = sdk(Path("docs/downloads/slop-web.zip"))
    if identity((count.DIR / "Kern SIMD.wasm").read_bytes()) != current[SDK[0]]:
        raise ValueError("Rebuild and stage the SDK first")
    versions = {t:run(t, "--version").splitlines()[0] for t in
                ("clang", "clang++", "llvm-nm", "wasm-ld", "wat2wasm", "wasm2wat", "rustc", "asc", "node")}
    versions.update(zig=run("zig", "version"), v8=run("node", "-p", "process.versions.v8"))
    native = {n:records_native.inspect(n+" variable", specs[n]) for n in NAMES}
    data = dict(current=current, previous=sdk(short_counts.PREVIOUS), modules=specs, target=TARGET,
                versions=versions, machine=platform.machine(), sources=sources(), native=native)
    (HERE / "manifest.json").write_text(json.dumps(data, indent=2)+"\n")
    return files, specs, long


def lengths(cpu, peers, specs, mode):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = HERE / (mode+".host.json")
    results = {}
    available = os.sched_getaffinity(0)
    try:
        with Capture(log, exclude=[cpu]) as session:
            os.sched_setaffinity(0, [cpu])
            for tick, side in enumerate(field_runs.ORDERS):
                results[side] = {}
                names = NAMES[::-1] if tick else NAMES
                payload = dict(peers={n:peers[n] for n in names}, layout="common",
                               vary=mode=="rotating", rounds=ROUNDS)
                for j, engine in enumerate(records.ENGINES[::-1] if tick else records.ENGINES):
                    with session.trial("web", mode, 4*tick+j):
                        data = measure(engine, payload, "count.js")
                        results[side][engine] = data
                        for size, sample in data["samples"].items():
                            print(mode, side, engine, size,
                                  *(round(median(sample[n]), 3) for n in NAMES), flush=True)
    finally:
        os.sched_setaffinity(0, available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    data = dict(modules=specs, affinity=[cpu], conditions=conditions, engines=results, sources=sources())
    (HERE / (mode+".json")).write_text(json.dumps(data, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, specs, peers = build()
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        print(*NAMES, flush=True)
        for mode in short_tail.MODES:
            field_runs.study(args.cpu, HERE, mode, files, specs, rounds=ROUNDS, fingerprints=sources)
        for mode in LONG:
            lengths(args.cpu, peers, specs, mode)
