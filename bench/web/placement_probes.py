"""Measure alternate placements of a checked word store around a read-only count."""
import argparse
import json
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as p

BASE = "d85150636a946def937beebc5550dae70639f04d"
HERE = OUT / "placement"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/vectors/compiled/builds.json"
NAMES = ("Prior","Early","Hold","Late","Wide","Add","Narrow","Copy")
MODES = {"one":(0,16),"two":(0,32),"three":(0,48),"aligned":(0,64),
         "six":(0,96),"mixed":(127,0),"tiny":(15,0)}
ROUNDS = 7
GUARD = """local.get 7
        i64.const 1048576
        i64.ge_u
        if  ;; label = @3
          unreachable
        end"""
STORE = """local.set 5
        local.get 7
        i32.wrap_i64
        i32.const 4
        i32.mul
        local.get 5
        i64.store32 offset=327680 align=1"""
SCALE = "i32.wrap_i64 i32.const 4 i32.mul"
WRITE = "i64.store32 offset=327680 align=1"


def sources():
    return {**p.sources(), "placement_probes.py":identity((SRC / "placement_probes.py").read_bytes())}


def change(batch, name):
    if name in ("Prior","Copy"):
        return batch
    if batch.count(GUARD)!=1 or batch.count(STORE)!=1:
        raise ValueError("Unexpected store site")
    guard = GUARD
    addr = "local.get 7 "+SCALE
    store = f"local.set 5 {addr} local.get 5 {WRITE}"
    if name == "Early":
        guard += " "+addr
        store = WRITE
    elif name == "Hold":
        guard += " local.get 7"
        store = f"local.set 5 {SCALE} local.get 5 {WRITE}"
    elif name == "Late":
        # The count cannot change i or write memory. Every invalid
        # request still traps before making an address or writing.
        guard = ""
        store = f"local.set 5 {GUARD} {addr} local.get 5 {WRITE}"
    elif name == "Wide":
        store = store.replace(SCALE,"i64.const 4 i64.mul i32.wrap_i64")
    elif name == "Add":
        store = store.replace(addr,addr+" i32.const 327680 i32.add").replace("offset=327680 ","")
    elif name == "Narrow":
        store = store.replace("i64.store32","i32.wrap_i64 i32.store")
    else:
        raise ValueError(name)
    return batch.replace(GUARD,guard).replace(STORE,store)


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    saved, p.HERE = p.HERE, HERE
    try:
        batch, leaf = p.compile_slop(OLD,"baseline")
        files, specs = {}, {}
        for name in NAMES:
            files[name], specs[name], _ = p.slop(name,change(batch,name),leaf)
        expected = json.loads(ARCHIVE.read_text())["modules"]["Slop"]
        if specs["Prior"] != specs["Copy"] or specs["Prior"] != expected:
            raise ValueError("Changed baseline")
        if len(set(files.values())) != len(NAMES)-1:
            raise ValueError("Duplicate probe")
        return files, specs
    finally:
        p.HERE = saved


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files, specs = variants()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        p.study(args.cpu,HERE,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)
