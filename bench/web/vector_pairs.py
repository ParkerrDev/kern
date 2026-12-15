"""Compare ladders of single and paired loads with a common checked tail."""
import argparse
import os

from build import SRC
from counter_memory import identity
import vector_probes as first
from vector_probes import p, count, SIZE, MASK

HERE = first.HERE / "pairs"
NAMES = ("Prior","Rise","Pairs","PairsEnd","Chain","Exit","Single","Copy")


def sources():
    return {**first.sources(), "vector_pairs.py":identity((SRC / "vector_pairs.py").read_bytes())}


def paired(name):
    # Chain starts with a single load. Pairs starts with none. After
    # the ladder a single full vector may remain before the final bytes.
    chain = name == "Chain"
    last = name == "PairsEnd"
    n = SIZE+(" i32.const 1 i32.sub" if last else "")
    parts = ["block (result i32)", count(0) if chain else "i32.const 0"]
    for i in range(int(chain),6,2):
        parts += [f"{SIZE} i32.const {16*(i+2)+last} i32.lt_u br_if 0",
                  count(i),count(i+1),"i32.add i32.add"]
    # Append the unpaired vector at floor(n/16)*16 - 16 when needed.
    parts += ["end",f"{n} i32.const 16 i32.and"]
    if chain:
        parts.append("i32.eqz")
    parts.append(f"""if (result i32) local.get 4 i32.wrap_i64
        {n} i32.const 112 i32.and i32.add v128.load offset=64 align=1
        {MASK} i32.popcnt else i32.const 0 end i32.add""")
    return " ".join(parts)


def change(batch, name):
    if name in ("Prior","Copy","Rise"):
        return first.change(batch,name)
    last = name == "PairsEnd"
    base = first.change(batch,"RiseEnd" if last else "Rise")
    ladder = first.prefix("Rise",last)
    if name in ("Pairs","PairsEnd","Chain"):
        if base.count(ladder)!=1:
            raise ValueError("Changed ladder")
        return base.replace(ladder,paired(name))
    # Keep the prefix on the stack at the common exit. Either return
    # it immediately for a multiple of 16 or add an overlapping suffix.
    left = base.index(ladder)
    right = base.index("end\n            local.get 5\n          end",left)
    tail = f"""local.get 4 local.get 9 i64.add i32.wrap_i64 v128.load offset=64 align=1
        {MASK} i32.const 0 {SIZE} i32.sub i32.const 15 i32.and i32.shr_u i32.popcnt"""
    if name=="Exit":
        body = f"block (result i32) {ladder} {SIZE} i32.const 15 i32.and i32.eqz br_if 0 {tail} i32.add end"
    elif name=="Single":
        # The final load also starts at zero for a 16-byte field.
        # Skip the shift for that case.
        body = f"{SIZE} i32.const 16 i32.eq if (result i32) {count(0)} else {first.prefix('Rise',True)} {tail} i32.add end"
    else:
        raise ValueError(name)
    return base[:left]+body+" i64.extend_i32_u local.set 5 "+base[right:]


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    _, old = first.variants()
    saved, p.HERE = p.HERE, HERE
    try:
        batch, leaf = p.compile_slop(first.OLD,"baseline")
        files, specs = {}, {}
        for name in NAMES:
            files[name], specs[name], _ = p.slop(name,change(batch,name),leaf)
            if name in old and old[name] != specs[name]:
                raise ValueError("Changed control")
        if len(set(files.values())) != len(NAMES)-1:
            raise ValueError("Duplicate probe")
        return files, specs
    finally:
        p.HERE = saved


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files, specs = variants()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        p.study(args.cpu,HERE,files,specs,rounds=first.ROUNDS,modes=first.MODES,fingerprint=sources)
