"""Compare Slop's stack and local renderers with invariant AssemblyScript controls."""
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
import swizzle

HERE = OUT / "stack-frames"
BASE = SRC / "history/hoist/scene.json"
PREVIOUS = Path("build/previous-frames.zip")
NAMES = ("Stack", "Portable", "Relaxed", "Halfwords", "AS shift", "AS portable",
         "Stack Q15", "Local", "AS all", "Copy", "AS copy")
COPIES = {"Copy":"Stack", "AS copy":"AS shift"}
PEERS = [name for name in NAMES if name.startswith("AS ")]


def sources():
    inputs = (Path("src/wasm_simd.s"), Path("src/wasm_stack.s"), SRC / "stack_frames.py")
    return {**hoist.sources(), **{str(p):sha256(p.read_bytes()).hexdigest() for p in inputs}}


def path(name):
    return HERE / (name+".wasm")


def compile_wat(name, text):
    source = path(name).with_suffix(".wat")
    source.write_text(text)
    run("wat2wasm", source, "-o", path(name))


def controls():
    # Verify the prior SDK members and all hand-edited controls against the
    # published constant placement trial. Only AS portable is a new peer.
    with ZipFile(PREVIOUS) as package:
        for name, suffix in (("Halfwords","simd"), ("Relaxed","relaxed")):
            path(name).write_bytes(package.read(f"slop-web/ripples-{suffix}.wasm"))
    source = HERE / "loops.ts"
    text = replace(halfwords.adapted(), "i16x8.shr_u(pair,11)", "i16x8.shr_s(pair,11)")
    source.write_text(replace(text, "i8x16.swizzle(table,index)", "i8x16.relaxed_swizzle(table,index)"))
    run("asc", source, "--enable", "simd", "--enable", "relaxed-simd", "--optimize",
        "--noAssert", "--runtime", "stub", "-o", path("AS relaxed"))
    text = run("wasm2wat", path("AS relaxed"))
    shift = hoist.move(text, True, True, False)
    compile_wat("AS shift", shift)
    portable = shift.replace("i16x8.shr_s", "i16x8.shr_u").replace("i8x16.relaxed_swizzle", "i8x16.swizzle")
    if portable.count("i8x16.swizzle") != 5 or "relaxed_" in portable:
        raise ValueError("Review the portable lookup")
    compile_wat("AS portable", portable)
    compile_wat("AS all", hoist.move(q15.transform(text, True), True, True, True))
    for name, base in (("Local","Relaxed"), ("Stack Q15","Stack")):
        text = q15.transform(run("wasm2wat", path(base)), False)
        compile_wat(name, hoist.move(text, False, False, True))
    previous = json.loads(BASE.read_text())["sha256"]
    for name in ("Halfwords", "Relaxed", "Local", "AS relaxed", "AS all", "AS shift"):
        if sha256(path(name).read_bytes()).hexdigest() != previous[name]:
            raise ValueError(f"Mismatch with the earlier study for {name}")


def modules():
    HERE.mkdir(parents=True, exist_ok=True)
    for name, flag in (("Stack","--relaxed-simd"), ("Portable","--simd")):
        run("./slop", "build", halfwords.KERN, "--target", "wasm32", "--batch", flag, "-o", path(name))
    controls()
    files, hashes = {}, {}
    for name in NAMES:
        binary = path(COPIES.get(name, name))
        run("wasm-validate", binary)
        wat = run("wasm2wat", binary)
        binary.with_suffix(".wat").write_text(wat+"\n")
        binary.with_suffix(".dis").write_text(run("wasm-objdump", "-d", binary)+"\n")
        if wat.count("i32x4.dot_i16x8_s") != 5:
            raise ValueError(f"Review the cache loop for {name}")
        raw = binary.read_bytes()
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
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
