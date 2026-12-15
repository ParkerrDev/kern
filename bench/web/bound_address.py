"""Vary when the scaled store address is computed and when the counter advances."""
import argparse
import os

from build import SRC
from counter_memory import identity
import bound_probes as first
from bound_probes import p, replace

HERE = first.HERE / "address"
NAMES = ("Prior","Direct","Step","Late","Next","Carry","Post","Copy")


def sources():
    return {**first.sources(),"bound_address.py":identity((SRC / "bound_address.py").read_bytes())}


def change(batch, name):
    if name in ("Prior","Copy","Direct","Step"):
        return first.change(batch,name)
    code = first.change(batch,"Step" if name in ("Next","Post") else "Direct")
    # At this site the whole index is a local read times four. The
    # counter cannot change the caller's local. Re-read it after the
    # count, or keep it on the operand stack until the last operation.
    check = """local.tee 4 i64.const 1048576 i64.ge_u
            if unreachable end local.get 4 i32.wrap_i64 i32.const 4 i32.mul"""
    guard = "i64.const 1048576 i64.ge_u if unreachable end"
    address = "i32.wrap_i64 i32.const 4 i32.mul"
    if name in ("Late","Next"):
        code = replace(code,check,guard)
        access = f"local.set 5 local.get 7 {address} local.get 5 i64.store32"
    elif name in ("Carry","Post"):
        code = replace(code,check,"local.tee 4 "+guard+" local.get 4")
        access = f"local.set 5 {address} local.get 5 i64.store32"
    else:
        raise ValueError(name)
    return replace(code,"i64.store32",access)


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    _, old = first.variants()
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
