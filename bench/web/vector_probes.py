"""Compare ways to count full SIMD groups in a checked short slice."""
import argparse
import json
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as p

BASE = "ea8590fba496204bc3928670608a4d105e8f6b97"
HERE = OUT / "vectors"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/bounds/compiled/builds.json"
NAMES = ("Prior","Rise","Jump","RiseEnd","JumpEnd","Nested","Groups","Copy")
MODES = {"one":(0,16),"two":(0,32),"aligned":(0,64),"six":(0,96),
         "mixed":(127,0),"tiny":(15,0),"middle":(127,128)}
ROUNDS = 7
SIZE = "local.get 9 i32.wrap_i64"
MASK = "local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask"


def count(i):
    return f"local.get 4 i32.wrap_i64 v128.load offset={80+16*i} align=1 {MASK} i32.popcnt"


def prefix(name, last):
    # Count floor(n/16) whole vectors, or floor((n-1)/16) when the
    # last load is unconditional. Neither form reads outside the field.
    if name.startswith("Rise"):
        parts = ["block (result i32)", "i32.const 0"] if last else ["block (result i32)", count(0)]
        for i in range(0 if last else 1, 7):
            parts.append(f"{SIZE} i32.const {16*(i+1)+last} i32.lt_u br_if 0 {count(i)} i32.add")
        return " ".join(parts)+" end"
    if name.startswith("Jump"):
        vectors = f"{SIZE} {'i32.const 1 i32.sub' if last else ''} i32.const 4 i32.shr_u"
        arms = " ".join(f"end {count(i)} i32.add" for i in reversed(range(7)))
        return "block (result i32) "*8+f"i32.const 0 {vectors} br_table 7 6 5 4 3 2 1 0 {arms} end"
    if name == "Nested":
        expr = count(6)
        for i in reversed(range(6)):
            expr = f"{count(i)} {SIZE} i32.const {16*(i+2)} i32.ge_u if (result i32) {expr} else i32.const 0 end i32.add"
        return expr
    if name == "Groups":
        parts = ["i32.const 0"]
        for size in (64,32,16):
            total = count(0)+"".join(f" {count(i)} i32.add" for i in range(1,size//16))
            parts.append(f"""{SIZE} i32.const {size} i32.and if (result i32)
                {total} local.get 4 i64.const {size} i64.add local.set 4
                else i32.const 0 end i32.add""")
        return " ".join(parts)
    raise ValueError(name)


def change(batch, name):
    if name in ("Prior","Copy"):
        return batch
    start = batch.index("else\n              local.get 9\n              i32.wrap_i64\n              i32.const 64")
    stop = batch.index("end\n            local.get 5\n          end",start)
    last = name.endswith("End")
    address = ("local.get 9 i64.const 15 i64.and" if name=="Groups" else "local.get 9")
    tail = f"""local.get 4 {address} i64.add i32.wrap_i64 v128.load offset=64 align=1 {MASK}
        i32.const 0 {SIZE} i32.sub i32.const 15 i32.and i32.shr_u i32.popcnt"""
    if not last:
        tail = f"{SIZE} i32.const 15 i32.and if (result i32) {tail} else i32.const 0 end"
    return batch[:start]+f"else {prefix(name,last)} {tail} i32.add i64.extend_i32_u local.set 5 "+batch[stop:]


def sources():
    return {**p.sources(), "vector_probes.py":identity((SRC / "vector_probes.py").read_bytes())}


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
