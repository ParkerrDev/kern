"""Measure the released and new compiler with the original and remixed C loops."""
import argparse
import json
import re

from build import SRC, run
import byte_build as b
from counter_memory import identity
import shuffle_probes as p
import shuffle_segments as s

HERE,KEYS,BASE = p.HERE,p.KEYS,p.BASE
COMPILED = HERE/"compiled"
PASSES = 128
REMIX = {"C segments":"Segments swizzle","C residues":"Or swizzle",
         "C gather":"Gather pre","C blend":"Blend swizzle"}
COPIES = {**b.COPIES,"Prior copy":"Prior","Segments copy":"C segments","Residues copy":"C residues"}
NAMES = (*b.NAMES,"Prior","Prior copy",*REMIX,"Segments copy","Residues copy")
PEERS = (*b.fb.PEERS,*REMIX)


def sources():
    return {**s.sources(),"shuffle_build.py":identity((SRC/"shuffle_build.py").read_bytes())}


def remap(body,temp):
    def slot(match):
        number = int(match[2])
        return match[1]+str(temp if number==6 else number+2 if number in (3,4,5) else number)
    return [re.sub(r"(local\.(?:get|set|tee) )(\d+)",slot,line) for line in body]


def remix(wat,name):
    # Preserve the three Clang address sequences, operations, tails and
    # loop controls. Replace the six shuffles that feed the operations.
    chunks = wat.split("\n  (func (;")
    for idx in (2,3,4):
        lines = chunks[idx+1].splitlines()
        if not lines[0].startswith(str(idx)+";)") or "(param i32 i32)" not in lines[0]:
            raise ValueError("Changed Clang function")
        temp = 2+len(lines[1].split())-1
        init,body,count = s.layout(name,temp+1)
        lines[1] = lines[1][:-1]+" v128"*(count+1)+")"
        at = [i for i,line in enumerate(lines) if "i8x16.shuffle" in line]
        if len(at)!=6 or lines[at[0]-1].strip()!="local.tee 6":
            raise ValueError("Changed Clang shuffle")
        start = lines.index("        local.tee 5")
        loads = lines[start:at[0]]+lines[at[0]+1:at[1]]
        if [x.strip() for x in loads if "tee" in x]!=["local.tee 5","local.tee 6","local.tee 7"]:
            raise ValueError("Changed input registers")
        loads = [line.replace("local.tee","local.set") for line in loads]
        # Original uses of the first two columns can be interleaved with
        # comparisons. Keep those uses and feed them the new columns.
        use = ["        local.get 5"]
        for i,slot in ((2,6),(4,7)):
            before = lines[at[i-1]+1:at[i]]
            if [x.strip() for x in before[-2:]]!=["local.get 5","local.get 6"]:
                raise ValueError("Changed column operands")
            use.extend(before[:-2]+["        local.get "+str(slot)])
        body = remap(body,temp)+["local.set 7","local.set 6","local.set 5"]
        lines[start:at[-1]+1] = loads+["        "+x for x in body]+use
        loop = next(i for i,x in enumerate(lines) if x.strip().startswith("loop "))
        lines[loop:loop] = ["      "+x for x in init]
        chunks[idx+1] = "\n".join(lines)
    return "\n  (func (;".join(chunks)


def build():
    b.COMPILED = COMPILED
    files = b.compile_all()
    meta = json.loads((COMPILED/"builds.json").read_text())
    code = json.loads((COMPILED/"code.json").read_text())
    prev = json.loads((p.PREVIOUS/"builds.json").read_text())
    prior = COMPILED/"Prior.wasm"
    prior_dir = HERE/"original"
    prior_dir.mkdir(exist_ok=True)
    prior.write_bytes(p.released(prior_dir).read_bytes())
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
    parser.add_argument("--trial",help="new session directory below build/web-bench/byte-shuffles")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = build()
    if args.trial:
        p.PASSES,p.sources = PASSES,sources
        p.launch(HERE/args.trial,args.cpu,files)
