"""Compare cached renderer loop bounds, shift lowering and fill loops."""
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

SOURCE = SRC / "history/8ada99d/ripples-simd.wat"
BASE = "957a8d1d5e59dae4ada13e9bc45f8e29609e5776abac5c7c2f8a747bab948b3b"
HERE = OUT / "bound-probe"
PASSES = 360


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return source.replace(old, new)


def limit(text):
    # At least eight rows of four pixels, so the end byte is at least 128.
    # Local 89 held the stride, which is dead after the single cache setup.
    text = replace(text, "      local.set 92\n", """      local.tee 92
      i32.const 64
      i32.sub
      local.set 89
""")
    for depth in (8, 12):
        pad = " " * depth
        check = pad + ("\n" + pad).join(("local.get 92", "local.get 91", "i32.sub",
                                          "i32.const 64", "i32.ge_u"))
        text = replace(text, check, pad + "local.get 91 local.get 89 i32.le_u")
    return text


def countdown(text):
    # x (local 5) is dead until the suffix. Count 16-pixel steps.
    text = replace(text, """        local.get 92
        local.get 91
        i32.sub
        i32.const 64
        i32.ge_u""", "        local.get 8 i32.const 4 i32.shr_u local.tee 5")
    return replace(text, """            local.get 92
            local.get 91
            i32.sub
            i32.const 64
            i32.ge_u""", "            local.get 5 i32.const 1 i32.sub local.tee 5")


def multiply(text):
    # Bias the low and high fields before packing the row to cancel
    # q15mulr's rounding. Only bits 9..13 of each halfword are visible.
    text = replace(text, """        local.get 45
        i32.const 16383""", """        local.get 45
        i32.const 256 i32x4.splat i32x4.sub
        i32.const 16383""")
    text = replace(text, """        local.get 63
        i32.const 15""", """        local.get 63
        i32.const 512 i32x4.splat i32x4.sub
        i32.const 15""")
    text = replace(text, "      local.set 86\n", "      local.set 86\n      i32.const 64 i16x8.splat local.set 17\n")
    shift = "i32.const 9\n            i32x4.shr_u\n            local.get 85"
    if text.count(shift) != 5:
        raise ValueError("Review the five shift sites")
    return text.replace(shift, "local.get 17 i16x8.q15mulr_sat_s local.get 85")


def fill(text, size):
    # Change both broadcast loops, keeping the overlapping final store.
    tag = "block  ;; label = @4\n"
    for begin in (text.rindex("i32.const 1028"), text.index("i32.const 1028")):
        start = text.index(tag, begin)
        end = text.index(tag, start + len(tag))
        if "v128.store offset=48" not in text[start:end]:
            raise ValueError("Review the fill loop")
        stores = "\n".join(f"local.get 7 local.get 9 v128.store offset={i} align=4"
                           for i in range(0, size, 16))
        loop = f"""local.get 7 i32.const {size} i32.add local.get 5 i32.le_u
          if loop
          {stores}
          local.get 7 i32.const {size} i32.add local.tee 7
          i32.const {size} i32.add local.get 5 i32.le_u br_if 0 end end
          """
        text = text[:start] + loop + text[end:]
    return text


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    base = SOURCE.read_text()
    edge = limit(base)
    texts = dict(base=base, limit=edge, count=countdown(base), q15=multiply(edge),
                 fill=fill(edge, 64), eight=fill(edge, 128), sixteen=fill(edge, 256), copy=base)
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
        raise ValueError("Baseline differs from 8ada99d")
    return files, hashes


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--shape", choices=("wide", "scene", "panorama"), default="wide")
    args = cli.parse_args()
    stem = args.shape
    w, h, passes = {"wide": (2400, 160, PASSES), "scene": (960, 400, PASSES),
                    "panorama": (48000, 8, 600)}[stem]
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
    log = HERE / f"{stem}.host.json"
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        for reverse in (False, True):
            side = "reverse" if reverse else "forward"
            results[side] = {}
            inputs = dict(files=files, labels=list(files), peers=[], rust="", width=w,
                          height=h, passes=passes, rounds=7, reverse=reverse)
            for index, engine in enumerate(ENGINES[::-1] if reverse else ENGINES):
                with session.trial("web", "bounds", index + len(ENGINES) * int(reverse)):
                    data = measure(engine, inputs, "pixels.js")
                    results[side][engine] = data
                    print(engine, side, {k: round(median(v) / passes, 5) for k, v in data["samples"].items()},
                          flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    sources = {str(p): sha256(p.read_bytes()).hexdigest() for p in
               (SOURCE, SRC / "bound_probe.py", SRC / "pixels.js", SRC / "bench.py")}
    data = dict(sha256=hashes, affinity=[args.cpu], conditions=conditions, engines=results, sources=sources)
    (HERE / f"{stem}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
