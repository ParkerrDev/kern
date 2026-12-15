"""Compare exact small loads with a scalar loop on calls below one vector."""
import argparse
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as probes
import scan_sums

HERE = OUT / "row-tiny"
NAMES = ("Prior", "Each", "Halves", "Small", "Bytes", "Simple", "Copy")
MODES = {**probes.MODES, "tiny":(15,0)}


def sources():
    return {**scan_sums.sources(), "scan_tiny.py":identity((SRC / "scan_tiny.py").read_bytes())}


def partials():
    parts = []
    for n, load in ((8, "v128.load64_zero"), (4, "v128.load32_zero"), (2, "v128.load16_splat")):
        parts.append(f"""local.get 9 i32.wrap_i64 i32.const {n} i32.and if
            local.get 4 i32.wrap_i64 {load} offset=80 align=1
            local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
            i32.const {(1<<n)-1} i32.and i32.popcnt i64.extend_i32_u local.get 5 i64.add local.set 5
            local.get 4 i64.const {n} i64.add local.set 4 end""")
    return " ".join(parts)+"""
        local.get 9 i32.wrap_i64 i32.const 1 i32.and if
            local.get 4 i32.wrap_i64 i64.load8_u offset=80 local.get 10 i64.eq
            i64.extend_i32_u local.get 5 i64.add local.set 5 end"""


def generate(name):
    code = scan_sums.grouped("First" if name == "Simple" else "Each")
    if name == "Each":
        return code
    code = code.replace("i64.const 16 i64.sub i64.const 112", "i64.const 128")
    tail = "local.get 9 i64.const 15 i64.and local.set 6 " + probes.FINAL
    if name == "Halves":
        return code.replace(tail, partials())
    small = partials() if name != "Bytes" else """local.get 9 local.tee 6 i32.wrap_i64 if
        loop local.get 4 local.get 6 i64.add i32.wrap_i64 i64.load8_u offset=79
        local.get 10 i64.eq i64.extend_i32_u local.get 5 i64.add local.set 5
        local.get 6 i64.const 1 i64.sub local.tee 6 i32.wrap_i64 br_if 0 end end"""
    return code.replace(tail, f"local.get 9 i32.wrap_i64 i32.const 16 i32.lt_u if {small} else {tail} end")


def variants():
    HERE.mkdir(exist_ok=True, parents=True)
    batch, leaf = probes.compile_slop(probes.OLD, "old")
    pattern = "local.get 9\n        local.get 10\n        call 1"
    files, specs = {}, {}
    for name in NAMES:
        code = batch if name in ("Prior", "Copy") else batch.replace(pattern, generate(name))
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
        probes.study(args.cpu, HERE, files, specs, modes=MODES, fingerprint=sources)
