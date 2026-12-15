"""Compare seven exact ways to read three interleaved byte fields."""
import argparse
import json
from pathlib import Path
import platform

from build import OUT, SRC, run
import byte_build as b
from counter_memory import identity
import pair_runs as r
from scan_build import compilers

BASE = "0ff9a8ca39fcff7514bb33f06b55724837997607"
HERE = OUT/"byte-shuffles"
COMPILED = HERE/"probes"
PREVIOUS = SRC/"history/byte-predicates"
KEYS = dict.fromkeys(("middle","ascending","choose"),3)
TYPES = ("Blend","Blend pre","Blend swizzle","Or","Or pre","Gather","Gather pre")
COPIES = {"Copy":"Slop","C copy":"C SIMD"}
NAMES = ("Slop",*TYPES,"C SIMD",*COPIES,"Reset")
PASSES = 64


def sources():
    return {**b.sources(),"shuffle_probes.py":identity((SRC/"shuffle_probes.py").read_bytes())}


def layout(name,first):
    # For lane j in block k, the byte at 16*k+j belongs to field
    # (k+j) % 3. Blend one field, then permute by (3*row+field) % 16.
    constants,init,body = {},[],[]
    def mask(lanes):
        lanes = tuple(lanes)
        text = "v128.const i8x16 "+" ".join(map(str,lanes))
        if name.endswith((" pre"," swizzle")):
            if lanes not in constants:
                slot = first+len(constants)
                constants[lanes] = slot
                init.extend([text,"local.set "+str(slot)])
            return "local.get "+str(constants[lanes])
        return text

    def source(k):
        return "local.get "+str(3+k%3)

    for field in range(3):
        idx = [3*i+field for i in range(16)]
        if name.startswith("Gather"):
            for block in range(3):
                select = [j%16 if j//16==block else 128 for j in idx]
                body.extend([source(block),mask(select),"i8x16.swizzle"])
                if block:
                    body.append("v128.or")
            continue
        if name.startswith("Blend"):
            body.extend([source(field),source(field-1),source(field+1)])
            for residue in (1,0):
                body.extend([mask(255 if i%3==residue else 0 for i in range(16)),"v128.bitselect"])
        else:
            for residue in range(3):
                select = mask(255 if i%3==residue else 0 for i in range(16))
                body.extend([source(field-residue),select,"v128.and"])
                if residue:
                    body.append("v128.or")
        order = [i%16 for i in idx]
        if name.endswith(" swizzle"):
            body.extend([mask(order),"i8x16.swizzle"])
        else:
            body.extend(["local.tee 6","local.get 6","i8x16.shuffle "+" ".join(map(str,order))])
    return init,body,len(constants)


def rewrite(wat,name):
    chunks = wat.split("\n  (func (;")
    count = 0
    for i,chunk in enumerate(chunks):
        if "v128.load offset=32 align=1" not in chunk:
            continue
        prefix,rest = chunk.split("v128.load offset=32 align=1\n        local.set 5\n")
        old,suffix = rest.split("        local.set 5\n        local.set 4\n        local.set 3",1)
        if old.count("i8x16.shuffle")!=6:
            raise ValueError("Changed released loop")
        locals_text = prefix.split("(local ",1)[1].split(")",1)[0]
        first = 1+len(locals_text.split())
        if first<=6:
            raise ValueError("Missing temporary")
        init,body,n = layout(name,first)
        prefix = prefix.replace("(local "+locals_text+")","(local "+locals_text+" v128"*n+")")
        prefix = prefix.replace("    block  ;;", "".join("    "+line+"\n" for line in init)+"    block  ;;",1)
        chunks[i] = (prefix+"v128.load offset=32 align=1\n        local.set 5\n"+
                     "".join("        "+line+"\n" for line in body)+
                     "        local.set 5\n        local.set 4\n        local.set 3"+suffix)
        count += 1
    if count!=len(KEYS):
        raise ValueError("Changed number of byte triples")
    return "\n  (func (;".join(chunks)


def released(directory):
    flags = ["--target","wasm32","--batch","--no-solver","--simd"]
    for key in b.KEYS:
        flags.extend(["--export",key+":u8"])
    path = directory/"Slop.wasm"
    run(HERE/BASE[:7],"build",b.fb.SLOP,*flags,"-o",path)
    return path


def build():
    COMPILED.mkdir(parents=True,exist_ok=True)
    old = json.loads((PREVIOUS/"builds.json").read_text())["modules"]
    b.fb.HERE, b.fb.SRC, b.fb.ARITY = COMPILED, b.SOURCE, b.KEYS
    b.fb.build_peers()
    wat = run("wasm2wat",released(COMPILED))
    for name in TYPES:
        path = COMPILED/(name+".wat")
        path.write_text(rewrite(wat,name))
        run("wat2wasm",path,"-o",path.with_suffix(".wasm"))
    modules, files, code = {},{},{}
    for name in NAMES:
        origin = COPIES.get(name,"Slop" if name=="Reset" else name)
        path = COMPILED/(name+".wasm")
        if name!=origin:
            path.write_bytes(files[origin]["wasm"])
        exports = {k:k if origin=="C SIMD" else "map."+k for k in KEYS}
        files[name] = dict(wasm=path.read_bytes(),exports=exports,base=131072 if origin=="C SIMD" else 0)
        m = b.fb.inspect(name,exports,code)
        if origin not in TYPES:
            before = old[origin]
            if m!={**before,"maps":{k:before["maps"][k] for k in KEYS}}:
                raise ValueError("Changed control")
        modules[name] = m
        print(name,m["bytes"],*(entry["instructions"] for entry in m["maps"].values()))
    meta = dict(baseline=BASE,versions=compilers(),machine=platform.machine(),sources=sources(),modules=modules)
    (COMPILED/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (COMPILED/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


def launch(folder,cpu,files):
    folder.mkdir()
    r.harness = lambda: (b.SOURCE/"driver.js").read_text()
    r.PASSES = PASSES
    r.study(folder,cpu,KEYS,files,sources())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",help="new session directory below build/web-bench/byte-shuffles")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = build()
    if args.trial:
        launch(HERE/args.trial,args.cpu,files)
