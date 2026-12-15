"""Compile packed floating-point rows and compare ways to load their columns."""
import argparse
import json
from pathlib import Path
import platform
import re
from zipfile import ZipFile

from build import OUT,SRC,run
from counter_memory import identity
import pair_runs as r
from point_sources import EXTS,KEYS,PEERS,peers,transpose
from records import body
from vector_code import listing

BASE = "be82bfef6882a83842e0c99812cfa24e37a66d08"
HERE = OUT/"points"
SLOP = Path("docs/web/points.kn")
ROWS = 32771
PROBES = ("Gather","Transpose","Windows")
COPY = {"C copy":"C SIMD","Transpose copy":"Transpose"}
FINAL = {"Copy":"Slop","Prior copy":"Prior","C copy":"C SIMD"}
STUDIES = {
    "layouts":(("Prior",*PROBES,"C SIMD",*COPY,"Reset"),COPY,"Transpose",64,("probe","again")),
    "compiled":(("Slop","Prior",*PEERS,*FINAL,"Reset"),FINAL,"Slop",128,("first","second")),
}


def sources():
    paths = [SLOP,SRC/"points/driver.js",*(SRC/f"vectors.{e}.in" for e in EXTS),
             *(SRC/name for name in ("point_sources.py","point_build.py","pair_runs.py","filter_runs.py",
                                     "bench.py","records.py","vector_code.py","scan_build.py","build.py"))]
    return {str(path):identity(path.read_bytes()) for path in paths}


def shuffle(w,indices):
    return "i8x16.shuffle "+" ".join(str(i*w+j) for i in indices for j in range(w))


def inputs(layout,n,w):
    lanes = 16//w
    lines = []
    if layout=="Transpose":
        regs = {i:i+3 for i in range(n)}
        for i in range(n):
            lines += ["local.get 1",f"v128.load 1 offset={i*16}",f"local.set {3+i}"]
        for out,l,rhs,indices in transpose(n,lanes):
            lines += [f"local.get {regs[l]}",f"local.get {regs[rhs]}",shuffle(w,indices)]
            if out not in "xyzw":
                regs[out] = len(regs)+3
                lines.append(f"local.set {regs[out]}")
        lines.extend(f"local.set {3+i}" for i in reversed(range(n)))
        return lines,len(regs)
    if layout=="Windows" and w==4 and n==4:
        # Pair two half-vector loads from adjacent rows before separating x/y.
        for j in range(2):
            for i in range(2):
                off = 32*i+8*j
                lines += ["local.get 1","local.get 1",f"v128.load64_zero 1 offset={off}",
                          f"v128.load64_lane 1 offset={off+16} 1",f"local.set {7+i}"]
            for i in range(2):
                lines += ["local.get 7","local.get 8",shuffle(4,range(i,8,2)),f"local.set {3+2*j+i}"]
        return lines,6
    for j in range(n):
        if layout=="Windows" and w==4:
            for off in (0,24):
                lines += ["local.get 1",f"v128.load 1 offset={off+4*j} align=4"]
            lines += [shuffle(4,[0,3,4,7])]
        else:
            first = "splat" if layout=="Windows" else "zero"
            lines += ["local.get 1"]*lanes+[f"v128.load{8*w}_{first} 1 offset={j*w}"]
            lines += [f"v128.load{8*w}_lane 1 offset={(i*n+j)*w} {i}" for i in range(1,lanes)]
        lines += [f"local.set {3+j}"]
    return lines,n


def rewrite(wat,layout):
    chunks = wat.split("\n  (func (;")
    for key,n in KEYS.items():
        index = int(re.search(r'\(export "map\.'+key+r'" \(func (\d+)\)\)',wat)[1])
        lines = chunks[index+1].splitlines()
        w = int(key[-2:])//8
        start = next(i for i,v in enumerate(lines) if v.strip().startswith("loop "))+1
        end = lines.index("        local.get 2",start)
        if "v128.store 1" not in "".join(lines[end:]) or lines[end+1].strip().split()[0]!=f"f{8*w}.const":
            raise ValueError("Changed compiler loop")
        ops,count = inputs(layout,n,w)
        lines[1] = "    (local i32 i32"+" v128"*count+")"
        lines[start:end] = ["        "+op for op in ops]
        chunks[index+1] = "\n".join(lines)
    return "\n  (func (;".join(chunks)


def inspect(path,exports,code,memory):
    run("wasm-validate",path)
    wat = run("wasm2wat",path)
    if "(import " in wat or f'(export "memory" (memory {memory}))' not in wat:
        raise ValueError("Unexpected ABI")
    dump = run("wasm-objdump","-d",path)
    # WABT 1.0.42 can omit the memory index when printing load32_zero.
    # Inspect each binary load/store and keep the original bytes for timing.
    if memory:
        for op in re.findall(r"\|\s+(v128\.(?:load|store).*?)\n",dump):
            if len(op.split())<4 or op.split()[2]!="1":
                raise ValueError("Wrong memory in "+op)
    path.with_suffix(".wat").write_text(wat+"\n")
    path.with_suffix(".dump").write_text(dump+"\n")
    text = run("node","--no-liftoff","--no-wasm-lazy-compilation","--wasm-num-compilation-tasks=1",
               "--print-wasm-code","-e",'new WebAssembly.Module(require("node:fs").readFileSync(process.argv[1]))',path)
    path.with_suffix(".asm").write_text(text+"\n")
    maps = {}
    for key,export in exports.items():
        idx = int(re.search(r'\(export "'+re.escape(export)+r'" \(func (\d+)\)\)',wat)[1])
        fn = body(wat,idx)
        lines,size = listing(text,idx)
        digest = identity(lines.encode())["sha256"]
        code[digest] = lines.splitlines()
        maps[key] = dict(index=idx,export=export,wat=identity(fn.encode()),vectors=fn.count("v128.store"),
                         instructions=size,listing=digest)
    return dict(**identity(path.read_bytes()),maps=maps)


def build(study):
    names,copies,reset,_,_ = STUDIES[study]
    folder = HERE/study
    folder.mkdir(parents=True,exist_ok=True)
    versions,rust = peers(folder)
    opts = ["build",SLOP,"--target","wasm32","--io","--batch"]
    for key in KEYS:
        opts.extend(["--export",key+":f"+key[-2:]])
    run(HERE/BASE[:7],*opts,"-o",folder/"Prior.wasm")
    run("./slop",*opts,"--simd","-o",folder/"Slop.wasm")
    if study=="layouts":
        wat = run("wasm2wat",folder/"Slop.wasm")
        for name in PROBES:
            path = folder/(name+".source.wat")
            path.write_text(rewrite(wat,name))
            run("wat2wasm",path,"-o",folder/(name+".wasm"))
    else:
        with ZipFile("docs/downloads/slop-web.zip") as sdk:
            for name,suffix in (("Prior",""),("Slop","-simd")):
                if (folder/(name+".wasm")).read_bytes()!=sdk.read("slop-web/points-batch"+suffix+".wasm"):
                    raise ValueError("SDK mismatch")
    files,modules,code = {},{},{}
    for name in names:
        origin = copies.get(name,reset if name=="Reset" else name)
        path = folder/(name+".wasm")
        if name!=origin:
            path.write_bytes(files[origin]["wasm"])
        peer = origin in PEERS
        exports = rust if origin=="Rust" else {key:key if peer else "map."+key for key in KEYS}
        files[name] = dict(wasm=path.read_bytes(),exports=exports,base=131072 if peer else 0)
        modules[name] = m = inspect(path,exports,code,int(not peer))
        print(name,m["bytes"],*(fn["instructions"] for fn in m["maps"].values()))
    generated = {path.name:identity(path.read_bytes()) for path in folder.iterdir() if path.suffix[1:] in EXTS}
    meta = dict(baseline=BASE,versions=versions,machine=platform.machine(),sources=sources(),
                generated=generated,modules=modules)
    (folder/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (folder/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study",choices=STUDIES)
    cli.add_argument("--trial",help="fresh run under build/web-bench/points")
    cli.add_argument("--cpu",type=int,default=0)
    args = cli.parse_args()
    if args.trial and not args.trial.isidentifier():
        cli.error("choose a fresh session without path components")
    files = build(args.study)
    if args.trial:
        folder = HERE/args.trial
        folder.mkdir()
        r.harness = lambda: (SRC/"points/driver.js").read_text()
        r.ROWS,r.PASSES = ROWS,STUDIES[args.study][3]
        r.study(folder,args.cpu,KEYS,files,sources())
