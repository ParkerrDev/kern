"""Vary the result path and the order of short and full vector tests."""
import argparse
import os
import re

from build import SRC
from counter_memory import identity
import vector_pairs as pair
import vector_probes as first
from vector_probes import p, SIZE

HERE = first.HERE / "split"
NAMES = ("Prior","Exit","Stack","Wide","Front","Prefix","Round","Copy")


def sources():
    return {**pair.sources(), "vector_split.py":identity((SRC / "vector_split.py").read_bytes())}


def change(batch, name):
    if name in ("Prior","Copy","Exit"):
        return pair.change(batch,name)
    code = pair.change(batch,"Exit")
    # Turn the two branches into an expression. The short branch can
    # return zero for an empty field and no longer needs a mutable sum.
    start = code.index("i64.const 0\n          local.set 5\n          block (result i64)")
    stop = code.index("end\n        local.set 5\n        local.get 7",start)
    level = code.index("if  ;; label = @5",start)
    mid = code.index("else block (result i32)",level)
    short = code[code.index("local.get 9",level):mid]
    short = re.sub(r"if  ;; label = @\d+", "if (result i64)", short)
    if short.count("local.set 5") != 4:
        raise ValueError("Changed short branches")
    short = short.replace("local.get 5\n                      i64.add","else i64.const 0").replace("local.set 5","")
    full = code[mid+5:code.index("local.set 5 end",mid)]
    if name=="Wide":
        full = full.replace(f"{SIZE} i32.const", "local.get 9 i64.const").replace("i32.lt_u", "i64.lt_u")
        full = full.replace("local.get 9 i64.const 15 i32.and", f"{SIZE} i32.const 15 i32.and")
    elif name=="Prefix":
        # Count two vectors for each complete 32-byte block. A single
        # unpaired full vector can follow, before the same final mask.
        full = full.replace(first.prefix("Rise",False),pair.paired("Pairs"))
    elif name=="Round":
        # Subtraction from the next multiple is equivalent to -n & 15
        # on the nonzero residual path.
        full = full.replace(f"i32.const 0 {SIZE} i32.sub i32.const 15 i32.and",
                            f"i32.const 16 {SIZE} i32.const 15 i32.and i32.sub")
    elif name not in ("Stack","Front"):
        raise ValueError(name)
    branches = f"i32.lt_u if (result i64) {short} else {full} end"
    if name=="Front":
        branches = f"i32.ge_u if (result i64) {full} else {short} end"
    return code[:start]+f"{SIZE} i32.const 16 {branches} "+code[stop:]


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    _, old = pair.variants()
    saved, p.HERE = p.HERE, HERE
    try:
        batch, leaf = p.compile_slop(first.OLD,"baseline")
        files, specs = {}, {}
        for name in NAMES:
            files[name], specs[name], _ = p.slop(name,change(batch,name),leaf)
            if name in old and old[name] != specs[name]:
                raise ValueError("Changed control")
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
        p.study(args.cpu,HERE,files,specs,rounds=first.ROUNDS,modes=first.MODES,fingerprint=sources)
