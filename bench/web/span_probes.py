"""Explore the boundary between the inlined counter and its long-slice helper."""
import argparse
import json
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as p
import scan_sums
import scan_tiny

BASE = "86120b71818bbb3d7fe0e98b2728d976c6ff91f3"
HERE = OUT / "spans"
OLD = HERE / "86120b7"
ARCHIVE = SRC / "history/row-scans/final/builds.json"
NAMES = ("Prior", "Peel", "Eights", "Fours", "Pairs", "Front", "Bits", "Copy")
MODES = {**scan_tiny.MODES, "upper":(127,256), "wide":(127,384), "large":(127,512)}
ROUNDS = 7


def sources():
    return {**scan_tiny.sources(), "span_probes.py":identity((SRC / "span_probes.py").read_bytes())}


def bit(size):
    return f"""local.get 9 i32.wrap_i64 i32.const {size} i32.and if
        local.get 5 {scan_sums.subtotal(size)} i64.extend_i32_u i64.add local.set 5
        local.get 5 local.get 9 i32.wrap_i64 i32.const {size-1} i32.and i32.eqz br_if 1 drop
        local.get 4 i64.const {size} i64.add local.set 4 end """


def loop(size):
    return f"""local.get 9 i64.const {size} i64.ge_u if
        local.get 9 local.set 6 loop
          local.get 5 {scan_sums.subtotal(size)} i64.extend_i32_u i64.add local.set 5
          local.get 4 i64.const {size} i64.add local.set 4
          local.get 6 i64.const {size} i64.sub local.tee 6 i64.const {size} i64.ge_u br_if 0
        end
        local.get 5 local.get 6 i64.eqz br_if 1 drop end """


def expand(width, prefix, retained):
    # The width must fit this driver's declared capacity. A shorter real
    # buffer would also need a capacity guard before the subtraction.
    assert 16 <= width <= 327600
    code = scan_tiny.generate("Small")
    start = code.index("block (result i64)") + len("block (result i64)")
    stop = code.index("local.get 9 i32.wrap_i64 i32.const 16 i32.lt_u if",start)
    groups = "".join(bit(size) for size in (64,32,16) if size < retained)
    guard = code[:start].replace("i64.const 128 i64.lt_u", f"i64.const {width} i64.lt_u")
    return guard + " " + prefix + groups + code[stop:]


def program(name):
    if name in ("Prior","Copy"):
        return scan_tiny.generate("Small")
    if name == "Peel":
        return expand(256,bit(128),128)
    if name == "Bits":
        return expand(512,bit(256)+bit(128),128)
    size = {"Eights":128,"Fours":64,"Pairs":32,"Front":16}[name]
    return expand(512,loop(size),size)


def variants(names=NAMES, emit=program, folder=HERE):
    folder.mkdir(parents=True, exist_ok=True)
    saved = p.HERE
    p.HERE = folder
    try:
        reference = json.loads(ARCHIVE.read_text())["modules"]
        batch, leaf = p.compile_slop(p.OLD,"parent")
        pattern = "local.get 9\n        local.get 10\n        call 1"
        if batch.count(pattern) != 1:
            raise ValueError("Unexpected count site")
        actual, actual_leaf = p.compile_slop(OLD,"baseline")
        _, control, result = p.slop("baseline",actual,actual_leaf)
        if control != reference["Slop"] or actual != result or leaf != actual_leaf:
            raise ValueError("Changed baseline")
        files, specs = {}, {}
        for name in names:
            code = batch.replace(pattern, emit(name))
            files[name], specs[name], _ = p.slop(name,code,leaf)
        if specs["Prior"] != control or specs["Copy"] != control:
            raise ValueError("Changed probe controls")
        return files, specs
    finally:
        p.HERE = saved


def run(folder, generate, modes, fingerprint):
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files, specs = generate()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        p.study(args.cpu, folder, files, specs, rounds=ROUNDS, modes=modes, fingerprint=fingerprint)


if __name__ == "__main__":
    run(HERE,variants,MODES,sources)
