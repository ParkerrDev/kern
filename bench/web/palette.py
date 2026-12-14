"""Compare two exact dot products against the original packed frame arithmetic."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from bound_probe import replace
from build import OUT, SRC, run
import halfwords
import hoist
import q15_probe as q15
import stack_frames as stack
import swizzle

HERE = OUT / "palette"
BASE = SRC / "history/stack-frames/scene.json"
REFERENCE = Path("build/stack-reference.zip")
NAMES = ("Dot", "AS dot", "Portable dot", "AS portable dot", "Q15 dot", "AS Q15 dot",
         "Stack", "AS shift", "Portable", "AS portable", "Stack Q15", "AS all", "Copy", "AS copy")
COPIES = {"Copy":"Dot", "AS copy":"AS dot"}
PEERS = [name for name in NAMES if name.startswith("AS ")]
MATCHED = {"AS dot":"AS shift", "AS portable dot":"AS portable", "AS Q15 dot":"AS all"}


def sources():
    return {**stack.sources(), str(SRC / "palette.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def pack(low, high):
    return (low & 65535) | ((high & 65535) << 16)


def peer(text, rounded):
    # Apply the same factorization to the invariant AssemblyScript controls.
    # Preserve the scalar tails, direct loop, suffix and all memory accesses.
    bias = 23 if rounded else 22
    def constant(n):
        return "v128.const i32x4" + f" 0x{n:08x}"*4
    remove = f"{constant(0xff0c0d0b)}\n      local.set {bias}\n      "
    text = replace(text, remove, "")
    for slot, old, new in [(1,8,pack(8*69,-1255)), (3,65538,pack(2*69,69)),
                           (4,859671,pack(12459,12739))]:
        store = f"\n      local.set {bias + slot}\n"
        text = replace(text, constant(old)+store, constant(new)+store)
    load = f"local.get {bias}\n              "
    old = f"i32x4.min_s\n              local.get {bias+4}\n              i32x4.mul\n              i32x4.add"
    new = f"i16x8.min_s\n              local.get {bias+4}\n              i32x4.dot_i16x8_s"
    if text.count(load) != 5 or text.count(old) != 5:
        raise ValueError("Review the AssemblyScript color calculation")
    return text.replace(load, "").replace(old, new)


def rounded(text):
    # The two added vector constants move the row offset from slot 86 to 88.
    original = "v128.or\n        local.set 88"
    text = replace(text, original, original.replace("88","86"))
    changed = q15.transform(text, False)
    site = "i16x8.sub local.set 86"
    return hoist.move(replace(changed, site, site.replace("86","88")), False, False, True)


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    stack.HERE.mkdir(parents=True, exist_ok=True)
    with ZipFile(REFERENCE) as sdk:
        for name, suffix in (("Stack","relaxed"), ("Portable","simd")):
            stack.path(name).write_bytes(sdk.read("slop-web/ripples-"+suffix+".wasm"))
    stack.controls()
    original = json.loads(BASE.read_text())["sha256"]
    for name in NAMES[6:-2]:
        raw = stack.path(name).read_bytes()
        if sha256(raw).hexdigest() != original[name]:
            raise ValueError(f"Changed stack comparison for {name}")
        (HERE / (name+".wasm")).write_bytes(raw)
    for name, flag in (("Dot","--relaxed-simd"), ("Portable dot","--simd")):
        run("./slop", "build", halfwords.KERN, "--target", "wasm32", "--batch", flag,
            "-o", HERE / (name+".wasm"))
    files, hashes = {}, {}
    for index, name in enumerate(NAMES[:-2]):
        binary = HERE / (name+".wasm")
        wat = binary.with_suffix(".wat")
        if name in MATCHED or name == "Q15 dot":
            if name == "Q15 dot":
                text = rounded(run("wasm2wat", HERE / "Dot.wasm"))
            else:
                text = peer(run("wasm2wat", stack.path(MATCHED[name])), name == "AS Q15 dot")
            wat.write_text(text)
            run("wat2wasm", wat, "-o", binary)
        run("wasm-validate", binary)
        text = run("wasm2wat", binary)
        if (text.count("i32x4.dot_i16x8_s") != (10 if index < 6 else 5) or
                text.count("i16x8.min_s") != (5 if index < 6 else 0)):
            raise ValueError(f"Review the dot products for {name}")
        wat.write_text(text+"\n")
        binary.with_suffix(".dis").write_text(run("wasm-objdump", "-d", binary)+"\n")
        raw = binary.read_bytes()
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
    for copy, source in COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    swizzle.HERE.mkdir(parents=True, exist_ok=True)
    driver = (SRC / "pixels.js").read_text()
    (swizzle.HERE / "driver.js").write_text(replace(driver,
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}"))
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
        for shape in q15.SHAPES:
            q15.study(args.cpu, args.output, shape, files, hashes,
                      names=NAMES, peers=PEERS, fingerprints=sources)
