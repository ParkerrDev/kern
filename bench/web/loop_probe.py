"""Isolate prefix caching, final-row reuse, separate loops and unrolling."""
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

SOURCE = SRC / "history/15bc956/ripples-simd.wat"
BASE = "60b2d0252f9582c48e7cda5d2adc6e79b9297808f47e2bf95f419c8c24a914dc"
HERE = OUT / "loop-probe"
PASSES = 180


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return source.replace(old, new)


def prefix(source):
    return replace(source, "local.get 0\n    i32.const 32768", "local.get 8\n    i32.const 32768")


def last(source):
    # The cached vector is consumed before the same output store on the last row.
    return replace(prefix(source), "local.tee 88\n      i32.mul", "local.get 1 local.set 88\n      i32.mul")


def split(source):
    # Put every cached row in its own outer loop. The fallback still handles
    # all rows for wide uniforms, tiny inputs or too much scratch space.
    source = prefix(source)
    start = source.index("    loop  ;; label = @1\n      i32.const 0\n      local.set 5")
    row = source.index("        local.get 6\n        i32x4.splat", start)
    test = source.index("        local.get 6\n        local.get 88", row)
    packed = source.index("          local.get 62", test)
    direct = source.index("        else\n", packed)
    finish = source.index("        end\n        local.get 0\n        i32.const 1028", direct)
    suffix = source.index("      end\n      local.get 5\n      local.get 0", finish)
    end = source.index("    end)\n  (memory", suffix)
    common = source[finish+12:suffix] + source[suffix+10:end]
    fast = "    loop\n" + source[row:test] + source[packed:direct] + common + "    end return\n"
    fallback = source[start:test] + source[direct+13:finish] + source[finish+12:]
    return source[:start-8] + fast + "    end\n" + fallback


def unroll(source, n):
    # Batch n consecutive vectors with immediate offsets. A small final
    # loop covers the remaining groups. No vector is read twice.
    at = source.index("          loop  ;; label = @4\n            local.get 84")
    start = source.index("            local.get 84", at)
    step = source.index("            local.get 7\n            i32.const 16", start)
    end = source.index("          local.get 8\n          local.set 5", step)
    body = source[start:step]
    groups = "".join(body.replace(" align=4", f" offset={16*k} align=4") for k in range(n))
    inc = f"local.get 7 i32.const {16*n} i32.add local.set 7 " \
          f"local.get 91 i32.const {16*n} i32.add local.set 91"
    test = f"local.get 92 local.get 91 i32.sub i32.const {16*n} i32.ge_u"
    burst = f"{test} if loop\n{groups}{inc} {test} br_if 0 end end\n"
    rest = "local.get 91 local.get 92 i32.lt_u if\n" + source[at:end] + "end\n"
    return source[:at] + burst + rest + source[end:]


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    base = SOURCE.read_text()
    fast = split(base)
    texts = dict(base=base, prefix=prefix(base), last=last(base), split=fast,
                 pair=unroll(fast, 2), four=unroll(fast, 4), eight=unroll(fast, 8), copy=base)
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
        raise ValueError("Baseline differs from 15bc956")
    return files, hashes


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--panorama", action="store_true")
    args = cli.parse_args()
    stem = "panorama" if args.panorama else "scene"
    w, h, passes = (48000, 8, 600) if args.panorama else (960, 400, PASSES)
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
                with session.trial("web", "loops", index + len(ENGINES) * int(reverse)):
                    data = measure(engine, inputs, "pixels.js")
                    results[side][engine] = data
                    print(engine, side, {k: round(median(v) / passes, 5) for k, v in data["samples"].items()},
                          flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    sources = {str(p): sha256(p.read_bytes()).hexdigest() for p in
               (SOURCE, SRC / "loop_probe.py", SRC / "pixels.js", SRC / "bench.py")}
    data = dict(sha256=hashes, affinity=[args.cpu], conditions=conditions, engines=results, sources=sources)
    (HERE / f"{stem}.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
