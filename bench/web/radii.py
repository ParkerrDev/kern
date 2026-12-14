"""Build signed circular distances and the previous table lookup for six compilers."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC, run
import fills
import palette
import six
from swizzle import ORDERS, SHAPES

HERE = OUT / "radii"
PREVIOUS = Path("build/suffix-reference.zip")
BASE = SRC / "history/suffix/scene.json"
MODES = ("distance", "lookup")
LANGS = (*six.LANGS, "Hoisted")
COPIES = {f"Copy {m}":f"Slop {m}" for m in MODES}
NAMES = tuple(f"{lang} {m}" for m in MODES for lang in LANGS) + ("Slop relaxed", "Hoisted relaxed", *COPIES)
PEERS = [name for name in NAMES if not name.startswith(("Slop ", "Copy "))]
ROUNDS = 11
PASSES = {key:360 for key in SHAPES}


def generated():
    return {
        "c":six.adapt(six.c_source(False), [
            ("wasm_u16x8_shr(pair,11)", "wasm_i16x8_shr(pair,11)"),
            ("v128_t table = wasm_i8x16_make(0,1,2,3,4,3,2,1,0,0,0,0,0,0,0,0);",
             "v128_t height = wasm_u16x8_sub_sat(wasm_i16x8_splat(4), wasm_i16x8_abs(index));"),
            ("wasm_i8x16_swizzle(table,index)", "height"),
            ("add(mul(dx,dx),splat(2048))", "mul(dx,dx)"),
            ("add(add(value,wasm_i32x4_shl(q,8)),splat(4096))", "add(value,wasm_i32x4_shl(q,8))"),
        ]),
        "zig":six.adapt(six.zig_source(False), [
            ('extern fn @"llvm.wasm.swizzle"(table: Bytes, index: Bytes) Bytes;\n', ""),
            ("const Bytes = @Vector(16, u8);\n", ""),
            ("const H = @Vector(8, u16);", "const H = Half;"),
            ("const table = Bytes{ 0, 1, 2, 3, 4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0 };",
             "const radius: @Vector(8, u16) = @splat(4);"),
            ('@"llvm.wasm.swizzle"(table, @bitCast(index))', "radius -| @abs(index)"),
            ("(dx * dx + splat(2048))", "(dx * dx)"),
            (" + splat(4096)", ""),
        ]),
        "rs":six.adapt(six.rust_source(False), [
            ("i8x16, i8x16_swizzle,", "i16x8_abs, i16x8_splat,"),
            ("i16x8_min, u16x8_shr", "i16x8_min, i16x8_shr"),
            ("u16x8_shr(value, 11)", "i16x8_shr(value, 11)"),
            ("    let table = i8x16(0, 1, 2, 3, 4, 3, 2, 1, 0, 0, 0, 0, 0, 0, 0, 0);\n", ""),
            ("i8x16_swizzle(table, index)", "u16x8_sub_sat(i16x8_splat(4), i16x8_abs(index))"),
            ("add(moving, splat(2048))", "moving"),
            ("add(scaled(fixed), splat(4096))", "scaled(fixed)"),
        ]),
        "ts":six.adapt(six.assembly_source(False), [
            ("i16x8.shr_u(pair,11)", "i16x8.shr_s(pair,11)"),
            ("const table = i8x16(0,1,2,3,4,3,2,1,0,0,0,0,0,0,0,0)",
             "const height = i16x8.sub_sat_u(i16x8.splat(4),i16x8.abs(index))"),
            ("i8x16.swizzle(table,index)", "height"),
            ("i32x4.add(i32x4.mul(dx,dx),splat(2048))", "i32x4.mul(dx,dx)"),
            ("i32x4.add(i32x4.add(v,i32x4.shl(q,8)),splat(4096))", "i32x4.add(v,i32x4.shl(q,8))"),
        ]),
    }


def sources():
    inputs = {f"generated/distance/frame.{ext}":sha256(text.encode()).hexdigest() for ext,text in generated().items()}
    return {**six.sources(), **fills.sources(), **inputs, str(SRC / "radii.py"):sha256(Path(__file__).read_bytes()).hexdigest()}


def hoisted(wat):
    # Keep the operands outside the loop in both hand-edited controls.
    text = six.adapt(wat, [
        ("0x03020100 0x01020304 0x00000000 0x00000000", " ".join(["0x00040004"]*4)),
        *(("v128.const i32x4 "+" ".join([hexword]*4)+"\n          i32x4.add\n          ", "")
          for hexword in ("0x00000800","0x00001000")),
    ])
    if text.count("i8x16.swizzle") != 5 or text.count("i16x8.shr_u") != 5:
        raise ValueError("Review the hand-edited lookup")
    return text.replace("i16x8.shr_u","i16x8.shr_s").replace("i8x16.swizzle","i16x8.abs i16x8.sub_sat_u")


def inspect(path, name):
    if not name.endswith(" distance"):
        return six.inspect(path, name)
    run("wasm-validate", path)
    wat = run("wasm2wat", path)
    path.with_suffix(".wat").write_text(wat+"\n")
    path.with_suffix(".dis").write_text(run("wasm-objdump","-d",path)+"\n")
    count = 10 if name.startswith("Rust ") else 5
    for op,n in (("i16x8.abs",count), ("i16x8.shr_s",count), ("i16x8.add",count),
                 ("i32x4.dot_i16x8_s",2*count), ("i16x8.min_s",count), ("swizzle",0)):
        if wat.count(op) != n:
            raise ValueError(f"Review {name} {op} sites, found {wat.count(op)}")
    if wat.count("i16x8.sub_sat_u") < count:
        raise ValueError(f"Missing saturation in {name}")
    return path.read_bytes()


def modules():
    controls, _ = palette.modules()
    entries, original = {}, six.generated()
    for mode in MODES:
        folder = HERE / mode
        folder.mkdir(exist_ok=True, parents=True)
        for ext, source in generated().items():
            if mode == "lookup":
                source = original["portable/frame."+ext]
            (folder / ("frame."+ext)).write_text(source)
        entries["Rust "+mode] = six.build(folder, False)
    with ZipFile(PREVIOUS) as sdk:
        for mode, tag in (("lookup","simd"), ("relaxed","relaxed")):
            (HERE / ("Slop "+mode+".wasm")).write_bytes(sdk.read(f"slop-web/ripples-{tag}.wasm"))
    for mode, tag in (("lookup","portable"), ("relaxed","relaxed")):
        control = controls[six.CONTROLS["Hoisted "+tag]]
        (HERE / ("Hoisted "+mode+".wasm")).write_bytes(base64.b64decode(control))
    reference = json.loads(BASE.read_text())["sha256"]
    wat = HERE / "hoisted.wat"
    wat.write_text(hoisted(run("wasm2wat", HERE / "Hoisted lookup.wasm")))
    run("wat2wasm", wat, "-o", HERE / "Hoisted distance.wasm")
    files, hashes = {}, {}
    for name in NAMES[:-2]:
        language, mode = name.split()
        path = HERE / (name+".wasm")
        if language != "Hoisted" and (language != "Slop" or mode == "distance"):
            path.write_bytes((HERE / mode / (language+".wasm")).read_bytes())
        raw = inspect(path, name)
        files[name] = base64.b64encode(raw).decode()
        hashes[name] = sha256(raw).hexdigest()
        if mode != "distance" and hashes[name] != reference[name.replace(" lookup"," portable")]:
            raise ValueError(f"Changed control for {name} since 6036412")
    for copy, source in COPIES.items():
        files[copy], hashes[copy] = files[source], hashes[source]
    driver = fills.replace((SRC / "pixels.js").read_text(),
        "return {width,height,count,passes,order,samples,verified}",
        "return {width,height,count,passes,order,samples,verified,creation:[...runners.keys()]}")
    (HERE / "driver.js").write_text(driver)
    return files, hashes, entries


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    files, hashes, entries = modules()
    print(hashes, flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        args.output.mkdir(exist_ok=True, parents=True)
        versions = six.versions()
        for shape in SHAPES:
            fills.study(args.cpu, args.output, shape, files, hashes, names=NAMES, peers=PEERS,
                        entries=entries, directory=HERE, shapes=SHAPES, passes=PASSES,
                        rounds=ROUNDS, orders=ORDERS, fingerprints=sources, tools=versions)
