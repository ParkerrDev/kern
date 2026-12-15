"""Compare ways to check overflow of a sum with a nonnegative operand."""
import argparse
import json
import os

from build import OUT, SRC
from counter_memory import identity
import scan_probes as p

BASE = "d6b8c9ce6455cbbce898f73ef91519c844abde4e"
HERE = OUT / "sums"
OLD = HERE / BASE[:7]
ARCHIVE = SRC / "history/spans/compiled/builds.json"
NAMES = ("Prior","Right","Left","Both","Literal","Together","Copy")
MODES = {"one":(0,16),"aligned":(0,64),"mixed":(127,0),"tiny":(15,0),"middle":(127,128)}
ROUNDS = 7


def sources():
    return {**p.sources(),"sum_probes.py":identity((SRC / "sum_probes.py").read_bytes())}


def change(batch, name):
    original = """local.set 5
        local.tee 4
        local.get 5
        i64.add
        local.set 6
        local.get 6
        local.get 4
        i64.xor
        local.get 6
        local.get 5
        i64.xor
        i64.and
        i64.const 0
        i64.lt_s"""
    # For a nonnegative right (left) operand, only positive overflow
    # is possible. It wraps the sum below the left (right) operand.
    right = "local.set 5 local.tee 4 local.get 5 i64.add local.tee 6 local.get 4 i64.lt_s"
    left = "local.tee 5 i64.add local.tee 6 local.get 5 i64.lt_s"
    a, b, c = batch.split(original)
    if name not in NAMES:
        raise ValueError(name)
    first = right if name in ("Right","Both","Together") else original
    second = left if name in ("Left","Both","Together") else original
    code = a + first + b + second + c
    if name in ("Literal","Together"):
        check = """local.tee 5
        i64.const 63
        i64.gt_u
        if  ;; label = @3
          unreachable
        end
        local.get 5
        i64.shr_u"""
        for shift in (4,11):
            prefix = f"i64.const {shift}\n        "
            if code.count(prefix+check) != 1:
                raise ValueError("Unexpected shift count")
            code = code.replace(prefix+check,prefix+"i64.shr_u")
    return code


def variants():
    HERE.mkdir(parents=True,exist_ok=True)
    saved, p.HERE = p.HERE, HERE
    try:
        batch, leaf = p.compile_slop(OLD,"baseline")
        files, specs = {}, {}
        for name in NAMES:
            files[name], specs[name], _ = p.slop(name,change(batch,name),leaf)
        expected = json.loads(ARCHIVE.read_text())["modules"]["Slop"]
        if specs["Prior"] != specs["Copy"] or specs["Prior"] != expected:
            raise ValueError("Changed baseline")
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
        p.study(args.cpu,HERE,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=sources)
