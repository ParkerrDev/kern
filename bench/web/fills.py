"""Isolate the last-lane broadcast and stores after the constant prefix."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import sys
from zipfile import ZipFile

from bench import measure
from bound_probe import replace
from build import OUT, SRC, run
from pixels import ENGINES, WIDE_SHAPES
from swizzle import ORDERS

BASE = SRC / "history/six/scene.json"
SDK = Path("build/fill-reference.zip")
HERE = OUT / "fills"
SHAPES = {"edge":(1027,373), "odd":WIDE_SHAPES["odd"], "panorama":WIDE_SHAPES["panorama"]}
PASSES = {"edge":240, "odd":240, "panorama":480}
NAMES = ("Prior", "Shuffle", "Skip", "Edges", "One", "Two", "Four", "Direct", "Split", "Copy")
ORDINALS = dict(list(ORDERS.items())[:2])
ROUNDS = 7
SHUFFLE = "local.get 83 i8x16.shuffle" + " 12 13 14 15"*4
BROADCAST = "i32x4.extract_lane 3\n          i32x4.splat"
SHORT = """local.get 7 local.get 5 i32.lt_u if
    loop
      local.get 7 local.get 9 v128.store32_lane align=4 0
      local.get 7 i32.const 4 i32.add local.tee 7 local.get 5 i32.ne br_if 0
    end
  end"""


def vectors(count):
    stride = 16*count
    stores = "\n".join(f"local.get 7 local.get 9 v128.store offset={i} align=4" for i in range(0,stride,16))
    room = f"i32.const {stride} i32.add local.get 5 i32.le_u"
    return f"""local.get 7 {room} if
    loop
      {stores}
      local.get 7 i32.const {stride} i32.add local.tee 7 {room} br_if 0
    end
  end
"""


def variant(text, name):
    start = "i32.const 1028\n        i32.ge_u"
    stop = "local.get 0\n          local.set 5\n        end"
    begin = text.index(start)
    end = text.index(stop,begin)
    original = text[begin:end]
    if text.count(original) != 2 or original.count(BROADCAST) != 1:
        raise ValueError("Review both cached and direct suffixes")
    body = original
    if name in ("Shuffle","Direct"):
        body = body.replace(BROADCAST, SHUFFLE)
    if name in ("Skip","Edges"):
        at = body.rindex("block  ;; label = @4")
        tail = body[at:]
        if name == "Skip":
            body = body[:at]+"local.get 7 local.get 5 i32.lt_u if "+tail+" end\n"
        else:
            body = body[:at]+"local.get 7 i32.const 16 i32.add local.get 5 i32.le_u if "+tail+"else "+SHORT+" end\n"
    if name in ("One","Two","Four","Direct","Split"):
        count = {"One":1, "Two":2}.get(name,4)
        body = body[:body.index("block  ;; label = @4")]+vectors(count)
        if name == "Split":
            body += vectors(1)
        body += SHORT+"\n"
    if name not in ("Prior","Shuffle","Skip","Copy"):
        body = replace(body, start, "i32.const 1025 i32.ge_u")
    return text.replace(original, body)


def sources():
    inputs = ("fills.py", "bench.py", "pixels.js", "pixels.py", "build.py", "bound_probe.py", "swizzle.py")
    return {str(SRC/p):sha256((SRC/p).read_bytes()).hexdigest() for p in inputs}


def modules():
    HERE.mkdir(exist_ok=True, parents=True)
    with ZipFile(SDK) as package:
        raw = package.read("slop-web/ripples-relaxed.wasm")
    original = json.loads(BASE.read_text())["sha256"]["Slop relaxed"]
    if sha256(raw).hexdigest() != original:
        raise ValueError("Use the reference SDK from 902f5e6")
    base = HERE / "Prior.wasm"
    base.write_bytes(raw)
    text = run("wasm2wat", base)
    hashes, files = {}, {}
    for name in NAMES:
        path = HERE / (name+".wasm")
        wat = path.with_suffix(".wat")
        wat.write_text(variant(text,name)+"\n")
        run("wat2wasm", wat, "-o", path)
        run("wasm-validate", path)
        path.with_suffix(".dis").write_text(run("wasm-objdump","-d",path)+"\n")
        raw = path.read_bytes()
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
    if hashes["Copy"] != original or hashes["Prior"] != original or len(set(hashes.values())) != len(NAMES)-1:
        raise ValueError("Review the fill variants")
    driver = replace((SRC / "pixels.js").read_text(),
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}")
    (HERE / "driver.js").write_text(driver)
    return files, hashes


def study(cpu, folder, shape, files, hashes, *, names=NAMES, peers=(), entries=None, directory=HERE,
          shapes=SHAPES, passes=PASSES, rounds=ROUNDS, orders=ORDINALS, fingerprints=sources, tools=None):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = folder / f"{shape}.host.json"
    results = {}
    w, h = shapes[shape]
    available = os.sched_getaffinity(0)
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for tick, (side, (swap, reverse)) in enumerate(orders.items()):
            results[side] = {}
            ordered = {n:files[n] for n in (names[::-1] if swap else names)}
            payload = dict(files=ordered, labels=names, peers=peers, rust=entries or {}, width=w, height=h,
                           passes=passes[shape], rounds=rounds, reverse=reverse)
            for j, engine in enumerate(ENGINES[::-1] if tick % 2 else ENGINES):
                with session.trial("web", shape, tick*len(ENGINES)+j):
                    data = measure(engine, payload, (directory / "driver.js").resolve())
                    if data["creation"] != list(ordered):
                        raise ValueError(f"Unexpected {engine} creation order")
                    results[side][engine] = data
                    print(shape, side, engine, *(round(median(data["samples"][k])/passes[shape], 5)
                                                for k in names), flush=True)
    os.sched_setaffinity(0, available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    versions = tools or {t:run(t, "--version") for t in ("wasm2wat","wat2wasm")}
    data = dict(sha256=hashes, affinity=[cpu], conditions=conditions, engines=results,
                sources=fingerprints(), tools=versions, entries=entries or {})
    (folder / (shape+".json")).write_text(json.dumps(data, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    files, hashes = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        for shape in SHAPES:
            study(args.cpu, args.output, shape, files, hashes)
