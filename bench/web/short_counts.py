"""Compare checked short counters with the released SIMD leaf and a duplicate."""
import json
from pathlib import Path
from zipfile import ZipFile

from build import OUT, SRC, run
from count import encoded
from counter_memory import identity
from records import assemble, body

HERE = OUT / "short-counts"
PREVIOUS = Path("build/broadcast-reference.zip")
PRIOR = SRC / "records-normal.json"
SINGLE = ("Tree", "Exit", "Wide", "Jump", "Stack")
VARIANTS = ("Prior", "Forward", "Backward", "Overlap", "Compact", "Pair", "Ladder", *SINGLE, "Copy")
ARGS = "(param $a i64) (param $cap i64) (param $i i64) (param $n i64) (param $v i64) (result i64)"
GUARD = """
    local.get $i local.get $cap i64.gt_u if unreachable end
    local.get $n local.get $cap local.get $i i64.sub i64.gt_u if unreachable end
    local.get $v i64.const 255 i64.gt_u if unreachable end
    local.get $a local.get $i i64.add local.set $a"""
SLOW = "local.get $a local.get $cap local.get $i local.get $n local.get $v call 0"


def add(offset=0):
    return f"""local.get $a i32.wrap_i64 v128.load offset={offset} align=1
        local.get $v i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask i32.popcnt
        local.get $hits i32.add local.set $hits"""


def wrapper(name):
    if name in ("Prior","Copy"):
        return ""
    condition = "local.get $n i64.const 16 i64.sub i64.const -241 i64.and i64.eqz"
    if name == "Backward":
        step = """local.get $a local.get $n i64.const 16 i64.sub local.tee $n i64.add"""
        work = f"""loop
        {add().replace('local.get $a',step)}
        local.get $n i32.wrap_i64 br_if 0 end"""
    elif name in ("Forward","Pair"):
        size = 16 if name == "Forward" else 32
        if size == 32:
            condition = "local.get $n i64.const 32 i64.sub i64.const -225 i64.and i64.eqz"
        work = f"""loop
        {add()}
        {add(16) if size == 32 else ''}
        local.get $a i64.const {size} i64.add local.set $a
        local.get $n i64.const {size} i64.sub local.tee $n i32.wrap_i64 br_if 0 end"""
    elif name == "Ladder":
        work = ""
        for size in (128,64,32,16):
            work += f"""
        local.get $n i32.wrap_i64 i32.const {size} i32.and if
          {" ".join(add(i) for i in range(0,size,16))}
          local.get $a i64.const {size} i64.add local.set $a
        end"""
        condition = "local.get $n i64.const -241 i64.and i64.eqz"
    elif name in ("Overlap","Compact"):
        condition = "local.get $n i64.const 16 i64.sub i64.const 240 i64.lt_u"
        if name == "Overlap":
            work = f"""loop
        {add()}
        local.get $a i64.const 16 i64.add local.set $a
        local.get $n i64.const 16 i64.sub local.tee $n i64.const 16 i64.ge_u br_if 0 end
        local.get $n i32.wrap_i64 if
          local.get $a local.get $n i64.add i64.const 16 i64.sub i32.wrap_i64
          v128.load align=1 local.get $v i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
          i32.const 16 local.get $n i32.wrap_i64 i32.sub i32.shr_u i32.popcnt
          local.get $hits i32.add local.set $hits end"""
        else:
            # Count from the back. The last load starts at zero even if
            # fewer than 16 bytes remain. Shift off duplicate high lanes.
            work = """loop
        local.get $a i32.wrap_i64
        local.get $n i32.wrap_i64 i32.const 16 i32.sub local.tee $left
        i32.const 0 local.get $left i32.const 0 i32.gt_s select i32.add
        v128.load align=1 local.get $v i32.wrap_i64 i8x16.splat i8x16.eq i8x16.bitmask
        local.get $left i32.const 0 i32.lt_s if (param i32) (result i32)
          i32.const 1 local.get $n i32.wrap_i64 i32.shl i32.const 1 i32.sub i32.and end
        i32.popcnt local.get $hits i32.add local.set $hits
        local.get $left i64.extend_i32_u local.set $n
        local.get $left i32.const 0 i32.gt_s br_if 0 end"""
    else:
        raise ValueError(name)
    extra = "(local $left i32)" if name == "Compact" else ""
    return f"""(func {ARGS} (local $hits i32) {extra}
      {condition} if
        {GUARD}
        {work}
        local.get $hits i64.extend_i32_u return
      end
      {SLOW})"""


def single(leaf, name):
    # Rewrite only the two short loops in the previously released helper.
    start = leaf.index("local.get 6\n    i32.const 64\n    i32.ge_u")
    end = leaf.index("local.get 3\n    i64.const 16\n    i64.ge_u", start)
    head = leaf[:start]
    if head.count("i32.const 256") != 2:
        raise ValueError("Unexpected bulk loop")
    if name != "Wide":
        head = head.replace("i32.const 256", "i32.const 128")
    part = """local.get 5 v128.load offset={} align=1 local.get 15
              i8x16.eq i8x16.bitmask i32.popcnt"""
    tail = ""
    if name in ("Jump", "Stack"):
        # Carry the sum either through a local or across branch targets.
        stack = name == "Stack"
        tail += ("block (result i32) " if stack else "block ") * 8
        if stack:
            tail += "local.get 8 "
        tail += "local.get 6 i32.const 4 i32.shr_u br_table 7 6 5 4 3 2 1 0 "
        for _ in range(7):
            tail += "end " + ("" if stack else "local.get 8 ")
            tail += part.format(0) + " i32.add " + ("" if stack else "local.set 8 ")
            tail += "local.get 5 i32.const 16 i32.add local.set 5 "
        tail += "end " + ("local.set 8 " if stack else "")
    else:
        for size in ((128, 64, 32, 16) if name == "Wide" else (64, 32, 16)):
            subtotal = " ".join(part.format(i) + (" i32.add" if i else "") for i in range(0, size, 16))
            op = "i32.ge_u" if name == "Exit" else "i32.and"
            tail += f"""local.get 6 i32.const {size} {op} if
                local.get 8 {subtotal} i32.add local.set 8 """
            if name == "Exit":
                tail += f"""local.get 6 i32.const {size} i32.sub local.tee 6 i32.eqz if
                    local.get 8 i64.extend_i32_u return end """
            tail += f"local.get 5 i32.const {size} i32.add local.set 5 end "
    if name != "Exit":
        tail += "local.get 6 i32.const 15 i32.and local.set 6 "
    return head + tail + leaf[end:]


def driver(folder, name, functions):
    target = len(functions) - 1
    query = f"""(func (export "count") (param i32 i32 i32) (result i32)
      local.get 0 i64.extend_i32_u local.get 1 i64.extend_i32_u i64.const 0
      local.get 1 i64.extend_i32_u local.get 2 i64.extend_i32_u call {target} i32.wrap_i64)"""
    loop = (SRC / "records.wat").read_text().replace("$query",str(target+1))
    text = '(module (import "bench" "input" (memory 18)) (export "memory" (memory 0))\n'
    path = folder / (name+".driver.wasm")
    raw = assemble(path,text+"\n".join(functions+[query,loop])+")")
    wat = run("wasm2wat", path)
    test = folder / (name + ".test.wasm")
    assemble(test, wat[:-1] + f'(export "probe" (func {target})))')
    check = run("wasm2wat", test)
    if any(body(wat, i) != body(check, i) for i in range(target+3)):
        raise ValueError("Test changed the measured functions")
    path.with_suffix(".wat").write_text(wat+"\n")
    path.with_suffix(".dis").write_text(run("wasm-objdump","-d",path)+"\n")
    return encoded(raw), dict(driver=identity(raw),caller=target+2)


def prior():
    with ZipFile(PREVIOUS) as sdk:
        raw = sdk.read("slop-web/count-vector.wasm")
    expected = json.loads((SRC / "count.json").read_text())["modules"]["Kern SIMD"]
    if identity(raw)["sha256"] != expected["original_sha256"]:
        raise ValueError("Use the SDK from 5c3fc81")
    return raw


def modules():
    HERE.mkdir(parents=True,exist_ok=True)
    original = HERE / "Prior.wasm"
    original.write_bytes(prior())
    text = run("wasm2wat",original)
    leaf = body(text,text.count("\n  (func (;")-1)
    files, specs = {}, {}
    for name in VARIANTS:
        if name in SINGLE:
            files[name], specs[name] = driver(HERE, name, [single(leaf, name)])
            continue
        hot = wrapper(name)
        files[name], specs[name] = driver(HERE,name,[leaf,hot] if hot else [leaf])
    old = json.loads(PRIOR.read_text())["modules"]["Kern variable"]["driver"]
    if body(run("wasm2wat", HERE / "Prior.driver.wasm"), 0) != leaf:
        raise ValueError("Changed the reference counter")
    if specs["Prior"]["driver"] != old or specs["Copy"] != specs["Prior"]:
        raise ValueError("The reference driver changed")
    return files, specs


if __name__ == "__main__":
    import argparse
    import os
    from field_runs import PROBES, study
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int)
    args = cli.parse_args()
    files, specs = modules()
    print(run("node", SRC / "test_short_counts.mjs", HERE, *files), flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        print(*files, flush=True)
        for mode in PROBES:
            study(args.cpu, HERE, mode, files, specs)
