"""Isolate the cost of loading two triples and computing a signed median."""
import argparse
import re

from build import SRC, run
from counter_memory import MAGIC, identity, sections
from records import assemble, body
import pair_runs as r

MEDIAN = ("Original","Zero","Shuffle","Shared","Rank","ZeroRank","ShuffleShared","ShuffleRank",
          "ShuffleTwice","Scalar","Copy","Reset")
CHOOSE = ("Original","Zero","Shuffle","Scalar","Copy","Reset")
TRIALS = {"median64":MEDIAN, "choose64":CHOOSE}
SHUFFLE = """
  local.get 1 v128.load align=8 local.set 3
  local.get 1 v128.load offset=16 align=8 local.set 4
  local.get 1 v128.load offset=32 align=8 local.set 5
  local.get 3 local.get 4 i8x16.shuffle 0 1 2 3 4 5 6 7 24 25 26 27 28 29 30 31
  local.get 3 local.get 5 i8x16.shuffle 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23
  local.get 4 local.get 5 i8x16.shuffle 0 1 2 3 4 5 6 7 24 25 26 27 28 29 30 31
  local.set 5 local.set 4 local.set 3
"""
RANK = """
  local.get 3 local.get 5 local.get 4
  local.get 3 local.get 4 i64x2.lt_s local.tee 6
  local.get 4 local.get 5 i64x2.lt_s v128.xor v128.bitselect
  local.get 6 local.get 3 local.get 5 i64x2.lt_s v128.xor v128.bitselect
"""


def sources():
    return {**r.sources(),"pair_probes.py":identity((SRC/"pair_probes.py").read_bytes())}


def rewrite(wat, key, name):
    idx = int(re.search(r'\(export "map[.]'+key+r'" \(func (\d+)\)\)',wat)[1])
    old = body(wat,idx)[5:]
    start = old.index("local.get 1\n",old.index("br_if 1"))
    cut = old.index("local.get 2\n",start)
    end = old.index("v128.store",cut)
    loads, expr = old[start:cut], old[cut+len("local.get 2\n"):end]
    if name.startswith("Zero"):
        loads = loads.replace("load64_splat","load64_zero")
    if name.startswith("Shuffle"):
        loads = SHUFFLE
    if name.endswith("Shared"):
        # Use the same comparison for min and max by swapping the select arms.
        lo,hi = expr.split("local.tee 6")
        hi = " ".join(hi.split()).replace("local.get 3 local.get 4 local.get 3 local.get 4 i64x2.gt_s",
                                         "local.get 4 local.get 3 local.get 3 local.get 4 i64x2.lt_s",1)
        expr = lo+"local.tee 6 "+hi+"\n"
    if name.endswith(("Rank","Twice")):
        expr = RANK
    mid = loads+"\nlocal.get 2\n"+expr
    new = old[:start]+mid+old[end:]
    if name=="ShuffleTwice":
        # Two copies of the complete vector iteration, then the usual pair and tail.
        top = new.index("block ")
        stop = new.index("br 0",top)
        branch = new.index("end\n",new.index("end\n",stop)+4)+4
        loop = new[top:branch]
        iteration = new[start:stop]
        second = loop.replace("i32.const 2\n        i32.lt_u","i32.const 4\n        i32.lt_u",1)
        if second==loop:
            raise ValueError("Missing count check")
        new = new[:top]+second.replace("br 0",iteration+"br 0",1)+new[top:]
    if wat.count(old)!=1 or new==old:
        raise ValueError("Missed probe "+name)
    return wat.replace(old,new)


def reassemble(path,wat):
    # WABT moves the custom argument metadata after the code. Restore
    # Slop's section order so only the intended code bytes change.
    parts = sections(assemble(path,wat),(1,3,5,7,10,0))
    raw = MAGIC+b"".join(parts[k] for k in (1,3,5,7,0,10))
    path.write_bytes(raw)
    run("wasm-validate",path)
    return raw


def variants(key):
    folder = r.HERE / key
    folder.mkdir(parents=True,exist_ok=True)
    inputs = r.original(folder)
    path = folder / "Original.wasm"
    wat = run("wasm2wat",path)
    if reassemble(folder/"Roundtrip.wasm",wat)!=inputs["Original"]:
        raise ValueError("Unexpected changes from WAT round trip")
    programs = {}
    for name in TRIALS[key]:
        raw = inputs.get(name)
        if name in ("Copy","Reset"):
            raw = inputs["Original"]
        if raw is None:
            raw = reassemble(folder/(name+".wasm"),rewrite(wat,key,name))
        programs[name] = dict(wasm=raw,base=0,exports={key:"map."+key})
    if len({v["wasm"] for v in programs.values()})!=len(programs)-2:
        raise ValueError("Unexpected duplicate")
    return folder,programs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu",type=int)
    args = parser.parse_args()
    for key in TRIALS:
        folder,files = variants(key)
        if args.cpu is not None:
            r.study(folder,args.cpu,{key:3},files,sources())
