"""Check length dispatch before a short count and preserve its checked fallback."""
import argparse
import os

from build import SRC
from counter_memory import identity
import placement_probes as first
from placement_probes import p

HERE = first.HERE / "guard"
NAMES = ("Prior","Hot","Full","Tiny","Lead","Cold","FullWidth","Copy")


def sources():
    return {**first.sources(), "placement_guard.py":identity((SRC / "placement_guard.py").read_bytes())}


def parts(batch):
    head, body = batch.split("local.get 9\n        i64.const 128\n        i64.ge_u",1)
    call, body = body.split("else\n          local.get 9\n          i32.wrap_i64\n          i32.const 16",1)
    small, body = body.split("else\n            block (result i32)",1)
    vectors,tail = body.split("end\n        end\n        local.set 5\n        local.get 7",1)
    return (head,call[call.index("i64.const 80"):],small[small.index("local.get 9"):],
            "block (result i32) "+vectors, "local.set 5 local.get 7 "+tail)


def branch(condition, left, right):
    return f"{condition} if (result i64) {left} else {right} end "


def change(batch, name):
    if name in ("Prior","Copy"):
        return batch
    head, call, small, vectors, tail = parts(batch)
    # Here start and key are proved by the two masks. Keep the
    # 64-bit length for every test performed before the short guard.
    below = "local.get 9 i64.const 128 i64.lt_u"
    tiny = "local.get 9 i64.const 16 i64.lt_u"
    narrow = "local.get 9 i32.wrap_i64 i32.const 16 i32.lt_u"
    full = "local.get 9 i64.const 16 i64.sub i64.const 112"
    if name=="Hot":
        code = branch(below,branch(narrow,small,vectors),call)
    elif name=="Full":
        code = branch(below,branch(narrow.replace("lt_u","ge_u"),vectors,small),call)
    elif name=="Tiny":
        code = branch(tiny,small,branch(below,vectors,call))
    elif name=="Lead":
        code = branch(full+" i64.lt_u",vectors,branch(tiny,small,call))
    elif name=="Cold":
        code = branch(full+" i64.ge_u",branch(tiny,small,call),vectors)
    elif name=="FullWidth":
        code = branch(below.replace("lt_u","ge_u"),call,branch(tiny,small,vectors))
    else:
        raise ValueError(name)
    return head+code+tail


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
