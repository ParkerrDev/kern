"""Probe row arithmetic and the source span for copying repeated rows."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC, run
import fills
from swizzle import ORDERS

HERE = OUT / "tiles"
SDK = Path("build/repeated-reference.zip")
BASE = SRC / "history/repeated/scene.json"
LIMITS = {"Double":1<<30, "2 KiB":2048, "8 KiB":8192, "32 KiB":32768, "128 KiB":131072}
COPIES = {"Copy":"Prior", "Scalar copy":"Scalar"}
NAMES = ("Prior", "Clamp", "Scalar", *LIMITS, "Combined", *COPIES)
PEERS = ()
SHAPES = {"short":(8,1024), "strip":(8,48000), "tall":(160,2400)}
PASSES = {"short":4096, "strip":300, "tall":300}
ROUNDS = 9


def sources():
    return {**fills.sources(), str(SRC / "tiles.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def span(text, limit):
    # Source is fixed. Local 6 starts at one full row and doubles only
    # while below the threshold. The final count is still clipped.
    start = text.index("local.get 7\n      local.get 0\n      i32.const 2\n      i32.shl\n      i32.sub\n      local.set 5")
    end = text.index("local.get 1\n        i32.ne", start)
    if text[start:end].count("memory.copy") != 1:
        raise ValueError("Review the copy loop")
    return text[:start]+f"""local.get 7 local.get 0 i32.const 2 i32.shl local.tee 6 i32.sub local.set 5
      loop
        local.get 7 local.get 5
        local.get 6 local.get 1 local.get 7 i32.sub local.tee 0
        local.get 6 local.get 0 i32.lt_u select local.tee 0 memory.copy
        local.get 6 local.get 6 i32.add local.get 6
        local.get 6 i32.const {limit} i32.lt_u select local.set 6
        local.get 7 local.get 0 i32.add local.tee 7
        """+text[end:]


def scalar(text):
    # The frame guard already caps y at 1023 inside the cached path.
    # 89 and 90 hold the old scratch row count and stride. Local 5 is
    # overwritten with the vector end before use by the scalar tail.
    start = text.index("loop  ;; label = @3\n          local.get 6\n          i32x4.splat")
    end = text.index("local.set 88",start)
    if text[start:end].count("i32x4.mul") != 3:
        raise ValueError("Review the row inputs")
    return text[:start]+"""local.get 35 i32x4.extract_lane 0 local.set 89
        local.get 44 i32x4.extract_lane 0 local.set 90
        loop
          local.get 6 local.get 89 i32.sub local.tee 5 local.get 5 i32.mul
          local.get 90 i32.const 9 i32.shl i32.add
          i32.const 2 i32.shl i32.const 65535 i32.and
          local.get 6 i32.const 175 i32.sub local.tee 5 local.get 5 i32.mul
          local.tee 5 local.get 5 i32.const 8 i32.shr_u i32.const 2731 i32.mul
          i32.const 13 i32.shr_u i32.const 8 i32.shl i32.add
          i32.const 256 i32.add local.get 90 i32.const 10 i32.shl i32.sub
          i32.const 17 i32.shl i32.or i32x4.splat
          """+text[end:]


def variant(text, name):
    if name == "Clamp":
        clamp = "local.get 10\n          local.get 19\n          i32x4.min_s"
        if text.count(clamp) != 2:
            raise ValueError("Review the cached and direct clamps")
        return text.replace(clamp,"local.get 10",1)
    if name in ("Scalar","Combined"):
        text = scalar(text)
    if name in LIMITS or name == "Combined":
        text = span(text,LIMITS.get(name,8192))
    return text


def modules():
    HERE.mkdir(exist_ok=True, parents=True)
    source = HERE / "source.wasm"
    with ZipFile(SDK) as sdk:
        source.write_bytes(sdk.read("slop-web/ripples-simd.wasm"))
    original = json.loads(BASE.read_text())["sha256"]["Slop portable"]
    text = run("wasm2wat",source)
    files, hashes = {}, {}
    for name in NAMES[:-2]:
        binary = HERE / (name+".wasm")
        wat = binary.with_suffix(".wat")
        wat.write_text(variant(text,name)+"\n")
        run("wat2wasm",wat,"-o",binary)
        run("wasm-validate",binary)
        wat.write_text(run("wasm2wat",binary)+"\n")
        binary.with_suffix(".dis").write_text(run("wasm-objdump","-d",binary)+"\n")
        raw = binary.read_bytes()
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
    if hashes["Prior"] != original or len(set(hashes.values())) != len(hashes):
        raise ValueError("Review the tile variants")
    for copy,key in COPIES.items():
        files[copy], hashes[copy] = files[key], hashes[key]
    driver = fills.replace((SRC / "pixels.js").read_text(),
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}")
    first = "[0,7,0n,0n,0n]"
    cases = ", ".join(f"[{w},{h},7n,1012n,55n]" for w,h in
        ((4,8193),(5,2047),(7,2048),(11,2049),(17,1025),(63,1911),(65,5000),(374,1025)))
    (HERE / "driver.js").write_text(fills.replace(driver,first,cases+", "+first))
    return files, hashes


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
            fills.study(args.cpu, args.output, shape, files, hashes, names=NAMES, directory=HERE,
                        shapes=SHAPES, passes=PASSES, rounds=ROUNDS, orders=ORDERS, fingerprints=sources)
