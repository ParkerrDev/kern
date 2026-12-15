"""Measure the released and new compiler with the original and remixed C loops."""
import argparse
import json
import re

from build import SRC, run
import byte_build as b
from counter_memory import identity
import weight_probes as p
import weight_bias as s

HERE,KEYS,BASE = p.HERE,p.KEYS,p.BASE
COMPILED = HERE/"compiled"
PASSES = 256
REMIX = {"C shifted":"Shift late","C shift":"Shift","C late":"Late","C widen":"Widen"}
COPIES = {**b.COPIES,"Prior copy":"Prior","Shifted copy":"C shifted","Late copy":"C late"}
NAMES = (*b.NAMES,"Prior","Prior copy",*REMIX,"Shifted copy","Late copy")
PEERS = (*b.fb.PEERS,*REMIX)


def sources():
    return {**s.sources(),"weight_build.py":identity((SRC/"weight_build.py").read_bytes())}


def remix(wat,name):
    # Keep Clang's destination address, guard, induction variables and tail.
    # The hand-edited body reads from Clang's local 3, not Slop's local 1.
    chunks = wat.split("\n  (func (;")
    lines = chunks[6].splitlines()
    if not lines[0].startswith("5;)") or "(param i32 i32)" not in lines[0]:
        raise ValueError("Changed Clang function")
    loop = next(i for i,x in enumerate(lines) if x.strip().startswith("loop "))
    start = lines.index("        v128.load align=1")-1
    end = lines.index("        v128.store align=1")+1
    if ([v.strip() for v in lines[loop+1:start+1]]!=
            ["local.get 0","local.get 2","local.tee 4","i32.add","local.get 3"]
            or lines[end].strip()!="local.get 3"):
        raise ValueError("Changed Clang addresses")
    first = 2+len(lines[1].split())-1
    init,body,lanes = p.halves(name) if name=="Widen" else s.kernel(name)
    if body[0]!="local.get 2" or lanes!=16:
        raise ValueError("Changed output address")
    slots = sorted({int(x.split()[1]) for x in init+body[1:] if x.startswith("local.")} - {1})
    mapping = {1:3,**{v:first+i for i,v in enumerate(slots)}}
    def remap(line):
        return re.sub(r"(local\.(?:get|set|tee) )(\d+)",lambda m:m[1]+str(mapping[int(m[2])]),line)
    lines[1] = lines[1][:-1]+" v128"*len(slots)+")"
    lines[start:end] = ["        "+remap(x) for x in body[1:]]
    lines[loop:loop] = ["      "+remap(x) for x in init]
    chunks[6] = "\n".join(lines)
    return "\n  (func (;".join(chunks)


def build():
    b.COMPILED = COMPILED
    files = b.compile_all()
    meta = json.loads((COMPILED/"builds.json").read_text())
    code = json.loads((COMPILED/"code.json").read_text())
    prev = json.loads((p.PREVIOUS/"compiled-builds.json").read_text())
    prior = COMPILED/"Prior.wasm"
    prior_dir = HERE/"original"
    prior_dir.mkdir(exist_ok=True)
    prior.write_bytes(p.original(prior_dir).read_bytes())
    c = (COMPILED/"C SIMD.wat").read_text()
    for name in NAMES[len(b.NAMES):]:
        origin = COPIES.get(name,name)
        path = COMPILED/(name+".wasm")
        if name!=origin:
            path.write_bytes(files[origin]["wasm"])
        elif name in REMIX:
            source = path.with_suffix(".wat")
            source.write_text(remix(c,REMIX[name]))
            run("wat2wasm",source,"-o",path)
        files[name] = {**files["Slop" if origin=="Prior" else "C SIMD"],"wasm":path.read_bytes()}
        entry = b.fb.inspect(name,files[name]["exports"],code)
        meta["modules"][name] = entry
        print(name,entry["bytes"],*(entry["maps"][k]["instructions"] for k in KEYS))
    if meta["modules"]["Prior"]!=prev["modules"]["Slop"]:
        raise ValueError("Prior build drift")
    meta.update(baseline=BASE,sources=sources())
    (COMPILED/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (COMPILED/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",help="new session directory below build/web-bench/byte-weights")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = build()
    if args.trial:
        p.launch(HERE/args.trial,args.cpu,files,PASSES,sources())
