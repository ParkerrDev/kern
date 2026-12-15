"""Compare grouped reductions and exits without modifying any slice checks."""
import argparse
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as probes

HERE = OUT / "row-sums"
NAMES = ("Prior", "Bits", "Sum", "First", "Each", "Stack", "Copy")


def sources():
    return {**probes.sources(), "scan_sums.py":identity((SRC / "scan_sums.py").read_bytes())}


def subtotal(size):
    return " ".join(f"""local.get 4 i32.wrap_i64 v128.load offset={80+i} align=1
                       local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask i32.popcnt
                       {'i32.add' if i else ''}""" for i in range(0, size, 16))


def grouped(name):
    code = f"""local.set 4 drop drop
        local.get 9 i64.const 16 i64.sub i64.const 112 i64.lt_u if (result i64)
          {probes.CHECK} """
    exits = name in ("First", "Each")
    if exits:
        code += "block (result i64) "
    for size in (64, 32, 16):
        code += f"local.get 9 i32.wrap_i64 i32.const {size} i32.and if "
        if name == "Stack":
            code += "(result i32) " + subtotal(size) + " "
        else:
            code += "local.get 5 " + subtotal(size) + " i64.extend_i32_u i64.add local.set 5 "
        if exits and (size == 64 or name == "Each"):
            code += f"""local.get 5 local.get 9 i32.wrap_i64 i32.const {size-1}
                i32.and i32.eqz br_if 1 drop """
        code += f"local.get 4 i64.const {size} i64.add local.set 4 "
        code += "else i32.const 0 end " if name == "Stack" else "end "
        if name == "Stack" and size < 64:
            code += "i32.add "
    if name == "Stack":
        code += "i64.extend_i32_u local.set 5 "
    code += "local.get 9 i64.const 15 i64.and local.set 6 " + probes.FINAL + " local.get 5 "
    if exits:
        code += "end "
    return code + f"else {probes.ARGS} end"


def variants():
    HERE.mkdir(exist_ok=True, parents=True)
    batch, leaf = probes.compile_slop(probes.OLD, "old")
    pattern = "local.get 9\n        local.get 10\n        call 1"
    files, specs = {}, {}
    for name in NAMES:
        code = batch
        if name not in ("Prior", "Copy"):
            code = batch.replace(pattern, probes.inline(name) if name == "Bits" else grouped(name))
        files[name], specs[name], _ = probes.slop(name, code, leaf)
    return files, specs


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, specs = variants()
    print(*files, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        probes.study(args.cpu, HERE, files, specs, fingerprint=sources)
