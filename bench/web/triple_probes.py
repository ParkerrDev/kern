"""Compare three ways to read four packed triples without touching the next row."""
import argparse
import json
import re

from build import OUT, SRC, run
from counter_memory import identity
from pair_probes import reassemble
import pair_runs as r
from records import body

BASE = "b6633f27ed68ea9f02888782390054474a7f3400"
HERE = OUT/"word-triples"
KEYS = dict.fromkeys(("middle","ascending","choose","intensity"),3)
NAMES = ("Original","Transpose","Overlap","Split","Copy","Reset")
TRIALS = ("probes","again")


def sources():
    return {**r.sources(), **{k:identity((SRC/k).read_bytes()) for k in
            ("pair_runs.py","pair_probes.py","counter_memory.py","triple_probes.py")}}


def load(offset):
    return f"local.get 1 v128.load offset={offset} align=4"


def shuffle(*words):
    return "i8x16.shuffle "+" ".join(str(4*w+i) for w in words for i in range(4))


def plan(name):
    if name=="Transpose":
        # X = a0 b0 c0 a1, Y = b1 c1 a2 b2, Z = c2 a3 b3 c3
        # L = b0 c0 b1 c1, H = a2 b2 a3 b3
        return f"""
          {load(0)} local.tee 3 {load(16)} local.tee 4
          {shuffle(1,2,4,5)} local.set 6
          local.get 4 {load(32)} local.tee 5 {shuffle(2,3,5,6)} local.set 4
          local.get 3 local.get 4 {shuffle(0,3,4,6)} local.set 3
          local.get 6 local.get 4 {shuffle(0,2,5,7)} local.set 4
          local.get 6 local.get 5 {shuffle(1,3,4,7)} local.set 5
        """
    if name=="Split":
        # Share two pairs of adjacent words, then read column c directly.
        return f"""
          {load(0)} {load(12)} {shuffle(0,1,4,5)} local.set 3
          {load(24)} {load(32)} local.tee 5 {shuffle(0,1,5,6)} local.set 4
          local.get 3 local.get 4 {shuffle(0,2,4,6)}
          local.get 3 local.get 4 {shuffle(1,3,5,7)} local.set 4 local.set 3
          {load(8)} local.get 5 {shuffle(0,3,4,7)} local.set 5
        """
    if name!="Overlap":
        raise ValueError(name)
    # Each input vector starts and ends with the same column.
    return "\n".join(f"{load(i*4)} {load(i*4+24)} {shuffle(0,3,4,7)} local.set {3+i}" for i in range(3))


def rewrite(wat,key,name):
    idx = int(re.search(r'\(export "map[.]'+key+r'" \(func (\d+)\)\)',wat)[1])
    old = body(wat,idx)[5:]
    start = old.index("local.get 1\n",old.index("br_if 1"))
    end = old.index("local.set 5\n",start)+len("local.set 5")
    if old[start:end].count("v128.load32_lane")!=9 or wat.count(old)!=1:
        raise ValueError("Expected three full columns")
    return wat.replace(old,old[:start]+plan(name)+old[end:])


def original(folder):
    raw = r.library(folder/"Original.wasm",HERE/BASE[:7])
    measured = json.loads((SRC/"history/median-pairs/builds.json").read_text())["modules"]["Slop"]
    if identity(raw)["sha256"]!=measured["sha256"]:
        raise ValueError("Changed previous module")
    return raw


def variants():
    folder = HERE/"variants"
    folder.mkdir(parents=True,exist_ok=True)
    old = original(folder)
    wat = run("wasm2wat",folder/"Original.wasm")
    if reassemble(folder/"Roundtrip.wasm",wat)!=old:
        raise ValueError("Changed original code")
    files = {}
    for name in NAMES:
        raw = old
        if name not in ("Original","Copy","Reset"):
            changed = wat
            for key in KEYS:
                changed = rewrite(changed,key,name)
            raw = reassemble(folder/(name+".wasm"),changed)
        files[name] = dict(wasm=raw,base=0,exports={k:"map."+k for k in KEYS})
    return files


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    programs = variants()
    if args.cpu is not None:
        for tag in TRIALS:
            folder = HERE/tag
            folder.mkdir(exist_ok=True)
            r.study(folder,args.cpu,KEYS,programs,sources())
