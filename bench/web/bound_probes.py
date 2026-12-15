"""Measure masked locals and bounds checks in the Slop row loop."""
import argparse
import json
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as p

BASE = "e8b6d51d473a9c201d92b08bfa04739d360fde61"
HERE = OUT / "bounds"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/sums/compiled/builds.json"
NAMES = ("Prior","Masks","Shift","Scale","Round","Direct","Step","Copy")
MODES = {"one":(0,16),"two":(0,32),"aligned":(0,64),"mixed":(127,0),"tiny":(15,0),"middle":(127,128)}
ROUNDS = 7


def sources():
    return {**p.sources(),"bound_probes.py":identity((SRC / "bound_probes.py").read_bytes())}


def replace(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Unexpected code for {before}")
    return source.replace(before,after)


def change(batch, name):
    if name not in NAMES:
        raise ValueError(name)
    if name in ("Masks","Round","Direct","Step"):
        # Here start <= 15 and key <= 255 by construction, and this
        # branch only runs at lengths <= 127 in a 327600-byte buffer.
        start = batch.index("i64.const 327600\n          local.get 9")
        end = batch.index("i64.const 0\n          local.set 5",start)
        batch = batch[:start]+batch[end:]
    original = """local.tee 4
        i64.const -2305843009213693952
        i64.sub
        i64.const 4611686018427387903
        i64.gt_u
        if  ;; label = @3
          unreachable
        end
        local.get 4
        i64.const 4
        i64.mul"""
    if name in ("Shift","Round"):
        batch = replace(batch,original,"""local.tee 4 i64.const 2 i64.shl local.tee 6
            i64.const 2 i64.shr_s local.get 4 i64.ne if unreachable end local.get 6""")
    if name in ("Scale","Direct","Step"):
        # The value is a read-only count with local arguments. A bad
        # destination and a bad count both trap without visible effects.
        batch = replace(batch,original,"""local.tee 4 i64.const 1048576 i64.ge_u
            if unreachable end local.get 4 i32.wrap_i64 i32.const 4 i32.mul""")
        batch = replace(batch,"""local.set 5
        local.tee 4
        i64.const 4194301
        i64.ge_u
        if  ;; label = @3
          unreachable
        end
        local.get 4
        i32.wrap_i64
        local.get 5
        i64.store32""","i64.store32")
    if name == "Step":
        # The store bounds i, and the body does not assign i again
        # between that guard and the final increment.
        batch = replace(batch,"""local.tee 4
        i64.const 1
        i64.add
        local.tee 6
        local.get 4
        i64.lt_s
        if  ;; label = @3
          unreachable
        end
        local.get 6""","i64.const 1 i64.add")
    return batch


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
