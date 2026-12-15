"""Measure checked alternatives to a call inside the compiled Slop loop."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
from count import encoded
from counter_memory import identity
from records import assemble, body, ENGINES, ROWS

HERE = OUT / "inline-count"
OLD = HERE / "b700700"
BASE = "b700700215df92dcfded496da84a8239541dfeb9"
NAMES = ("Prior", "Back", "Pairs", "Front", "Tail", "Bits", "Groups", "Copy")
MODES = {"aligned":(0,64), "mixed":(127,0), "middle":(127,128)}
SIDES = ("normal", "reversed")
ROUNDS = 7
ARGS = "i64.const 80 i64.const 327600 local.get 4 local.get 9 local.get 10 call 1"
CHECK = """i64.const 327600 local.get 9 i64.sub local.get 4 i64.lt_u
    local.get 10 i64.const 255 i64.gt_u i32.or if unreachable end
    i64.const 0 local.set 5"""
RESULT = "local.get 5"
ADD = """local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
    i32.popcnt i64.extend_i32_u local.get 5 i64.add local.set 5"""
FINAL = """local.get 6 i32.wrap_i64 if
    local.get 4 local.get 6 i64.add i32.wrap_i64 v128.load offset=64 align=1
    local.get 10 i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
    i32.const 16 local.get 6 i32.wrap_i64 i32.sub i32.shr_u
    i32.popcnt i64.extend_i32_u local.get 5 i64.add local.set 5 end"""


def group(step):
    loads = " ".join(f"local.get 4 i32.wrap_i64 v128.load offset={80+i} align=1 {ADD}"
                     for i in range(0, step, 16))
    return loads + f" local.get 4 i64.const {step} i64.add local.set 4"


def inline(name):
    guard = "local.get 9 i64.const 16 i64.sub i64.const -241 i64.and i64.eqz"
    if name == "Back":
        loop = f"""local.get 9 local.set 6 loop
            local.get 4 local.get 6 i64.const 16 i64.sub local.tee 6 i64.add
            i32.wrap_i64 v128.load offset=80 align=1 {ADD}
            local.get 6 i32.wrap_i64 br_if 0 end"""
    elif name in ("Front", "Pairs", "Tail"):
        step = 32 if name == "Pairs" else 16
        if step == 32:
            guard = "local.get 9 i64.const 32 i64.sub i64.const -225 i64.and i64.eqz"
        if name == "Tail":
            guard = "local.get 9 i64.const 16 i64.sub i64.const 240 i64.lt_u"
        loop = f"""local.get 9 local.set 6 loop {group(step)}
            local.get 6 i64.const {step} i64.sub local.tee 6 i32.wrap_i64
            {'i32.const 16 i32.ge_u' if name == 'Tail' else ''} br_if 0 end"""
        if name == "Tail":
            loop += " " + FINAL
    elif name in ("Bits", "Groups"):
        sizes = (64, 32, 16) if name == "Bits" else (128, 64, 32, 16)
        guard = f"local.get 9 i64.const 16 i64.sub i64.const {sizes[0]*2-16} i64.lt_u"
        loop = " ".join(f"local.get 9 i32.wrap_i64 i32.const {s} i32.and if {group(s)} end"
                        for s in sizes)
        loop += " local.get 9 i64.const 15 i64.and local.set 6 " + FINAL
    else:
        raise ValueError(name)
    return f"""local.set 4 drop drop {guard} if (result i64)
        {CHECK} {loop} {RESULT} else {ARGS} end"""


def compile_slop(compiler, name):
    path = HERE / (name+".wasm")
    run(compiler, "build", SRC / "scan_rows.kn", "--target", "wasm32", "--io", "--stream",
        "--simd", "-o", path)
    wat = run("wasm2wat", path)
    path.with_suffix(".wat").write_text(wat+"\n")
    if wat.count("\n  (func (;") != 6 or "call 5" not in body(wat, 0):
        raise ValueError("Unexpected Slop program")
    return body(wat, 0).replace("call 5", "call 1"), body(wat, 5)


def driver(name, functions, wrapper, idx):
    path = HERE / (name+".driver.wasm")
    prefix = '(module (import "bench" "input" (memory 69)) (export "memory" (memory 0)) '
    raw = assemble(path, prefix + "\n".join(functions+[wrapper]) + ")")
    wat = run("wasm2wat", path)
    path.with_suffix(".wat").write_text(wat+"\n")
    path.with_suffix(".dis").write_text(run("wasm-objdump", "-d", path)+"\n")
    return encoded(raw), dict(driver=identity(raw), caller=idx), wat


def slop(name, batch, leaf):
    wrapper = """(func (export "batch") (param i32 i32 i32 i32)
        local.get 0 i64.extend_i32_u local.get 1 i64.extend_i32_u
        local.get 2 i64.extend_i32_u local.get 3 i64.extend_i32_u call 0 drop)"""
    code, spec, wat = driver(name, [batch, leaf], wrapper, 0)
    if body(wat, 1) != leaf:
        raise ValueError("Changed checked helper")
    return code, spec, body(wat, 0)


def probes():
    HERE.mkdir(parents=True, exist_ok=True)
    batch, leaf = compile_slop(OLD, "old")
    pattern = "local.get 9\n        local.get 10\n        call 1"
    if batch.count(pattern) != 1:
        raise ValueError("Unexpected count operands")
    files, specs = {}, {}
    for name in NAMES:
        code = batch if name in ("Prior", "Copy") else batch.replace(pattern, inline(name))
        files[name], specs[name], result = slop(name, code, leaf)
        if code == batch and result != batch:
            raise ValueError("Changed compiled body")
    return files, specs


def sources():
    return {n:identity((SRC / n).read_bytes()) for n in
            ("scan_probes.py", "scan_rows.kn", "scan_rows.js", "records.py", "bench.py")}


def study(cpu, folder, files, specs, *, rounds=ROUNDS, modes=MODES, fingerprint=sources):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = folder / "host.json"
    results = {}
    available = os.sched_getaffinity(0)
    try:
        with Capture(log, exclude=[cpu]) as session:
            os.sched_setaffinity(0, [cpu])
            for tick, side in enumerate(SIDES):
                results[side] = {}
                names = list(files)[::-1] if tick else list(files)
                payload = dict(files={n:files[n] for n in names}, modes=modes, rows=ROWS,
                               rounds=rounds, reverse=bool(tick))
                for j, engine in enumerate(ENGINES[::-1] if tick else ENGINES):
                    with session.trial("web", "row scans", tick*len(ENGINES)+j):
                        data = measure(engine, payload, "scan_rows.js")
                        if data["creation"] != names:
                            raise ValueError("Changed creation order")
                        results[side][engine] = data
                        for mode, record in data["results"].items():
                            print(side, engine, mode, *(round(median(record["samples"][n]), 3)
                                                       for n in files), flush=True)
    finally:
        os.sched_setaffinity(0, available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    data = dict(modules=specs, affinity=[cpu], conditions=conditions, engines=results,
                sources=fingerprint(), modes=modes, rounds=rounds)
    (folder / "runs.json").write_text(json.dumps(data, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, specs = probes()
    print(*files, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        study(args.cpu, HERE, files, specs)
