"""Rebuild the complete row loops, including the alternative for tiny fields."""
import argparse
import json
import os
import platform
from pathlib import Path

from build import SRC
from counter_memory import identity
import records_native
import scan_build as first
import scan_probes as probes
import scan_tiny

HISTORY = SRC / "history/row-scans"
HERE = probes.HERE / "final"


def sources():
    return {**first.sources(), **scan_tiny.sources(),
            "scan_compare.py":identity((SRC / "scan_compare.py").read_bytes())}


def build(compiler, initial):
    # Retain the first compiled run and require all five peer programs
    # and the reference builds to reproduce before accepting a change.
    folder = probes.HERE / "compiled" if initial else HERE
    folder.mkdir(parents=True, exist_ok=True)
    _, prototypes = scan_tiny.variants()
    archive = json.loads((HISTORY / "initial/builds.json").read_text())
    files, specs, originals = {}, {}, {}
    for name, symbol in first.build_peers().items():
        files[name], specs[name] = first.peer(name, symbol)
    for name in ("Prior", "Slop", "Copy"):
        batch, leaf = probes.compile_slop(probes.OLD if name == "Prior" else compiler, name)
        files[name], specs[name], body = probes.slop(name, batch, leaf)
        if body != batch:
            raise ValueError("Changed Slop loop")
    for name in first.NAMES:
        path = probes.HERE / (name+".wasm")
        originals[name] = identity(path.read_bytes())
        if name in ("Slop", "Copy"):
            if specs[name] != prototypes["Each" if initial else "Small"]:
                raise ValueError("Compiler differs from prototype")
        elif specs[name] != archive["modules"][name] or originals[name] != archive["original"][name]:
            raise ValueError(f"Changed control {name}")
    specs = {n:specs[n] for n in first.NAMES}
    records_native.HERE = probes.HERE
    native = {name:records_native.inspect(name, specs[name]) for name in first.NAMES}
    record = dict(baseline=probes.BASE, versions=first.compilers(), machine=platform.machine(),
                  sources=first.sources() if initial else sources(), original=originals,
                  native=native, modules=specs)
    (folder / "builds.json").write_text(json.dumps(record, indent=2)+"\n")
    return folder, {n:files[n] for n in first.NAMES}, specs


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--initial", type=Path, help="rebuild the first run with this compiler")
    args = cli.parse_args()
    folder, files, specs = build(args.initial or "./slop", args.initial is not None)
    print(*files, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        probes.study(args.cpu, folder, files, specs, rounds=first.ROUNDS, modes=first.MODES,
                     fingerprint=first.sources if args.initial else sources)
