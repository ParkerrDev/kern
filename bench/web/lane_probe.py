"""Isolate loop scheduling, two 16-bit lanes per pixel and table lookup."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
from pixels import ENGINES

SOURCE = SRC / "history/7f138ba/ripples-simd.wat"
BASE = "28a809957787bace1aaa54d2d4502c4a4152316306d6d3afda0ce1561345c287"
HERE = OUT / "lane-probe"
PASSES = 180


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return source.replace(old, new)


def reorder(source):
    # Load the first column, finish the nine-bit chain, then start the second.
    at = source.index("            local.set 27\n            local.get 87")
    start = source.index("            local.get 87", at)
    middle = source.index("            local.get 27\n            local.get 45", start)
    end = source.index("            local.get 56\n            local.get 76", middle)
    return source[:start] + source[middle:end] + source[start:middle] + source[end:]


def narrow(source, compact, table):
    # Reuse otherwise dead vector locals for constants. Both caches still
    # reserve two rows so every variant renders the same direct suffix.
    init = """
    i32.const 2031647 i32x4.splat local.set 17
    i32.const 2097184 i32x4.splat local.set 18
    i32.const 262148 i32x4.splat local.set 20
    i32.const 65538 i32x4.splat local.set 22
    """
    if table:
        init = """
    i32.const 2031647 i32x4.splat local.set 17
    v128.const i8x16 0 1 2 3 4 3 2 1 0 0 0 0 0 0 0 0 local.set 18
    i32.const 65538 i32x4.splat local.set 22
    """
    source = replace(source, "    local.set 82\n", "    local.set 82\n" + init + "\n")
    row = "local.get 45 i32.const 16383 i32x4.splat v128.and"
    row += " local.get 63 i32.const 15 i32x4.shl v128.or"
    if table:
        # Add four to both ring indices. Mask each term before combining
        # to keep carries out of the upper field.
        row = """local.get 45 i32.const 2048 i32x4.splat i32x4.add
                 i32.const 16383 i32x4.splat v128.and
                 local.get 63 i32.const 4096 i32x4.splat i32x4.add
                 i32.const 15 i32x4.shl v128.or"""
    source = replace(source, "\n          local.set 63\n",
                     "\n          local.set 63\n          " + row + " local.set 63\n")
    start = source.index("            local.get 87\n            v128.load")
    end = source.index("            local.set 77", start)
    fields = "local.get 87 v128.load align=4"
    if not compact:
        fields += """ i32.const 16383 i32x4.splat v128.and
                      local.get 87 local.get 85 i32.add v128.load align=4
                      i32.const 15 i32x4.shl v128.or"""
    index = f"{fields} local.get 63 i32x4.add i32.const 9 i32x4.shr_u local.get 17 v128.and"
    if table:
        value = f"local.get 18 {index} i8x16.swizzle"
    else:
        value = f"""local.get 20 {index} local.tee 70
                    local.get 18 local.get 70 i16x8.sub i16x8.min_u i16x8.sub_sat_u"""
    loop = f"            {value} local.get 22 i32x4.dot_i16x8_s\n"
    source = source[:start] + loop + source[end:]
    if compact:
        source = replace(source, """        local.get 27
        v128.store align=4
        local.get 87
        local.get 85
        i32.add
        local.get 59""", """        local.get 27 i32.const 16383 i32x4.splat v128.and
        local.get 59""")
        source = replace(source, """        i32x4.add
        v128.store align=4""", """        i32x4.add i32.const 15 i32x4.shl v128.or
        v128.store align=4""")
    return source


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    base = SOURCE.read_text()
    texts = dict(base=base, order=reorder(base), split=narrow(base, False, False),
                 compact=narrow(base, True, False), table=narrow(base, True, True), copy=base)
    files, hashes = {}, {}
    for name, text in texts.items():
        wat = HERE / f"{name}.wat"
        wasm = wat.with_suffix(".wasm")
        wat.write_text(text)
        run("wat2wasm", wat, "-o", wasm)
        run("wasm-validate", wasm)
        data = wasm.read_bytes()
        hashes[name] = sha256(data).hexdigest()
        files[name] = base64.b64encode(data).decode()
    if hashes["base"] != BASE or hashes["copy"] != BASE:
        raise ValueError("Baseline differs from 7f138ba")
    return files, hashes


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, hashes = modules()
    if args.cpu is None:
        print(hashes)
        return
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    results = {}
    log = HERE / "probe.host.json"
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        for reverse in (False, True):
            side = "reverse" if reverse else "forward"
            results[side] = {}
            inputs = dict(files=files, labels=list(files), peers=[], rust="", width=960,
                          height=400, passes=PASSES, rounds=7, reverse=reverse)
            for index, engine in enumerate(ENGINES[::-1] if reverse else ENGINES):
                with session.trial("web", "lanes", index + len(ENGINES) * int(reverse)):
                    data = measure(engine, inputs, "pixels.js")
                    results[side][engine] = data
                    print(engine, side, {k: round(median(v) / PASSES, 5) for k, v in data["samples"].items()},
                          flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    sources = {str(p): sha256(p.read_bytes()).hexdigest() for p in
               (SOURCE, SRC / "lane_probe.py", SRC / "pixels.js", SRC / "bench.py")}
    data = dict(sha256=hashes, affinity=[args.cpu], conditions=conditions, engines=results, sources=sources)
    (HERE / "probe.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
