"""Measure early exits on whole vectors in the checked short count path."""
import argparse
import json
import os

from build import OUT,SRC,run
from counter_memory import identity
from records import body
import block_probes as short
import reduce_inline as inline
import scan_probes as p

BASE = "c9733e03729618bdf9cfbecd53197af89696e09a"
HERE = OUT/"vector-exits"
OLD = HERE/BASE[:7]
ARCHIVE = SRC/"history/reduction/compiled/builds.json"
NAMES = ("Prior","One","Pair","Four","Eight","Every","Narrow","Copy")
MODES = {"one":(0,16),"two":(0,32),"three":(0,48),"aligned":(0,64),"mixed":(127,0),
         "middle":(127,128),"prefix":(127,512),"double":(127,256)}
ROUNDS = 7


def sources():
    return {**short.sources(),**inline.sources(),"exit_probes.py":identity((SRC/"exit_probes.py").read_bytes())}


def caller(compiler,name):
    path = p.HERE/(name+".wasm")
    run(compiler,"build",SRC/"scan_rows.kn","--target","wasm32","--io","--stream","--simd","-o",path)
    wat = run("wasm2wat",path)
    path.with_suffix(".wat").write_text(wat+"\n")
    batch = body(wat,0)
    if wat.count("\n  (func (;")!=5 or "call " in batch or "i8x16.sub" not in batch:
        raise ValueError("Unexpected count structure")
    return batch


def replace(batch,code):
    # The long arm also uses a result block. Select the two nested
    # blocks in the vector arm and preserve the entire surrounding loop.
    mark = "block (result i32)  ;; label = @4\n            block (result i32)"
    if batch.count(mark)!=1 or batch.count(short.STOP)!=1:
        raise ValueError("Unexpected short arm")
    head,rest = batch.split(mark)
    return head+code+" "+rest[rest.index(short.STOP):]


def chain(exits,narrow=False):
    code = ["block (result i32) block (result i32)"]
    for offset in range(0,240,16):
        if offset:
            code.append(f"local.get 9 i64.const {offset+16} i64.lt_u br_if 0")
        code.append(short.mask(offset))
        if offset:
            code.append("i32.add")
        if offset//16<exits:
            op = "i32" if narrow else "i64"
            wrap = "i32.wrap_i64 " if narrow else ""
            code.append(f"local.get 9 {wrap}{op}.const {offset+16} {op}.eq br_if 1")
    return " ".join([*code,"end",short.suffix()])


def change(batch,name):
    if name in ("Prior","Copy"):
        return batch
    stop = {"One":1,"Pair":2,"Four":4,"Eight":8,"Every":15,"Narrow":2}[name]
    return replace(batch,chain(stop,name=="Narrow"))


def build(folder,names,transform):
    folder.mkdir(parents=True,exist_ok=True)
    saved,p.HERE = p.HERE,folder
    try:
        batch = caller(OLD,"baseline")
        files,specs = {},{}
        for name in names:
            code = transform(batch,name)
            files[name],specs[name],wat = p.driver(name,[code],inline.WRAPPER,0)
            if batch==code and body(wat,0)!=batch:
                raise ValueError("Changed baseline")
        expected = json.loads(ARCHIVE.read_text())["modules"]["Slop"]
        if specs["Prior"]!=specs["Copy"] or specs["Prior"]!=expected:
            raise ValueError("Changed control")
        if len(set(files.values()))!=len(names)-1:
            raise ValueError("Duplicate probe")
        return files,specs
    finally:
        p.HERE = saved


def variants():
    return build(HERE,NAMES,change)


def main(folder,create,fingerprint):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    files,specs = create()
    print(*files,flush=True)
    if args.cpu is not None:
        if args.cpu not in os.sched_getaffinity(0):
            cli.error("Supply an available CPU")
        p.study(args.cpu,folder,files,specs,rounds=ROUNDS,modes=MODES,fingerprint=fingerprint)


if __name__=="__main__":
    main(HERE,variants,sources)
