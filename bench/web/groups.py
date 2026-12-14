"""Compare cache loop bounds and group sizes on the 8a276e7 SDK."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC, run
import fills
from swizzle import ORDERS, SHAPES

HERE = OUT / "groups"
SDK = Path("build/radii-reference.zip")
BASE = SRC / "history/radii/scene.json"
MODES = {"portable":"simd", "relaxed":"relaxed"}
VARIANTS = ("Prior", "Swap", "Exact", "Three", "Four", "Six", "Eight")
SIZES = {"Three":3, "Four":4, "Six":6, "Eight":8}
NAMES = tuple(f"{v} {m}" for m in MODES for v in VARIANTS) + tuple(f"Copy {m}" for m in MODES)
PEERS = ()
ROUNDS = 9
PASSES = {key:300 for key in SHAPES}


def sources():
    return {**fills.sources(), str(SRC / "groups.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def variant(text, name):
    if name in ("Prior", "Copy"):
        return text
    # Use the first vector as a template. Both builds have identical local numbers.
    start = text.index("local.get 91\n        local.set 92")
    stop = text.index("local.get 92\n        local.get 93\n        i32.lt_u", start)
    begin = text.index("local.get 7", start)
    end = text.index("v128.store align=4", begin)
    group = text[begin:end]
    load = "local.get 92\n            v128.load align=4\n            local.get 88"
    if name == "Swap":
        for i in range(4):
            instr = "v128.load" + (f" offset={16*i}" if i else "") + " align=4"
            before = load.replace("v128.load align=4", instr)
            after = f"local.get 88 local.get 92 {instr}"
            if text.count(before) != (1 if i else 2):
                raise ValueError("Review the cached column loads")
            text = text.replace(before, after)
        return text

    count = 4 if name == "Exact" else SIZES[name]
    stride = count*16
    # A nonempty cached frame has at least 128 bytes. The final cache
    # address is at least (8-1)*4*4 + 16 even for a partial prefix.
    if name == "Exact":
        bound = "local.get 91 local.get 8 i32.const -16 i32.and i32.const 2 i32.shl i32.add"
        comparison = "i32.ne"
    else:
        bound = f"local.get 93 i32.const {stride} i32.sub"
        comparison = "i32.le_u"
    setup = f"{bound} local.set 90"
    stores = []
    for i in range(count):
        offset = f" offset={i*16}" if i else ""
        keep = "local.tee 83 " if i+1 == count else ""
        value = fills.replace(group, "v128.load align=4", f"v128.load{offset} align=4")
        stores.append(f"{value}{keep}v128.store{offset} align=4")
    body = f"""local.get 91 local.tee 92 local.get 90 {comparison} if
      loop
        {" ".join(stores)}
        local.get 7 i32.const {stride} i32.add local.set 7
        local.get 92 i32.const {stride} i32.add local.tee 92
        local.get 90 {comparison} br_if 0
      end
    end
    """
    text = text[:start]+body+text[stop:]
    return fills.replace(text, "local.set 93", "local.set 93 "+setup)


def modules():
    HERE.mkdir(exist_ok=True, parents=True)
    reference = json.loads(BASE.read_text())["sha256"]
    files, hashes = {}, {}
    with ZipFile(SDK) as sdk:
        for mode, tag in MODES.items():
            source = HERE / (mode+".wasm")
            source.write_bytes(sdk.read(f"slop-web/ripples-{tag}.wasm"))
            text = run("wasm2wat",source)
            for name in VARIANTS:
                key = name+" "+mode
                binary = HERE / (key+".wasm")
                wat = binary.with_suffix(".wat")
                wat.write_text(variant(text,name)+"\n")
                run("wat2wasm",wat,"-o",binary)
                run("wasm-validate",binary)
                wat.write_text(run("wasm2wat",binary)+"\n")
                binary.with_suffix(".dis").write_text(run("wasm-objdump","-d",binary)+"\n")
                raw = binary.read_bytes()
                files[key] = base64.b64encode(raw).decode()
                hashes[key] = sha256(raw).hexdigest()
            if hashes["Prior "+mode] != reference["Slop distance" if mode == "portable" else "Slop relaxed"]:
                raise ValueError(f"Review the {mode} starting module")
    if len(set(hashes.values())) != len(hashes):
        raise ValueError("Review the loop variants")
    for mode in MODES:
        files["Copy "+mode] = files["Prior "+mode]
        hashes["Copy "+mode] = hashes["Prior "+mode]
    driver = fills.replace((SRC / "pixels.js").read_text(),
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}")
    (HERE / "driver.js").write_text(driver)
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
