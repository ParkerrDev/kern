"""Measure prepared stateful calls against the original source loops."""
import argparse
import json
from pathlib import Path
import platform

from build import OUT,SRC,run
from counter_memory import identity
import events
import carry
import pair_runs as r
from point_build import inspect
import rolling_probes as probes
from scan_build import compilers

BASE = "58a62399aef452bd7ef9f5804db0351715f84a56"
HERE = OUT/"rolling"
WIDTHS = {"i32":4,"i64":8}
PEERS = ("C","C++","Rust","Zig","AssemblyScript")
KEYS = ("valid","edges","scattered")
ROWS = 2097155
PROBE = ("Prior",*probes.PROBES,"Prior B","Offsets B")
FINAL = ("Slop","Prior","Default",*PEERS,"Slop B","Prior B")
COPIES = {"Slop B":"Slop","Prior B":"Prior","C++":"C"}


def sources():
    paths = [events.KERN,events.RUST,*(SRC/f"events.{e}" for e in carry.EXTS[:-1]),
             *(SRC/f"carry.{e}.in" for e in carry.EXTS),
             *(SRC/f for f in ("rolling_runs.py","rolling_probes.py","rolling.js","events.py","carry.py",
                              "pair_runs.py","filter_runs.py","bench.py","build.py","scan_build.py",
                              "point_build.py","records.py","vector_code.py"))]
    return {str(p):identity(p.read_bytes()) for p in paths}


def library(compiler,word,path,grouped=True):
    fields = [flag for key in events.METHODS for flag in ("--export",key+(":i32" if word=="i32" else ""))]
    run(compiler,"build",events.KERN,"--target","wasm32","--io","--batch",
        *(["--opt"] if grouped else []),*fields,"-o",path)


def build(word,probing):
    folder = HERE/word
    folder.mkdir(exist_ok=True,parents=True)
    old = HERE/BASE[:7]
    library(old,word,folder/"Prior.wasm")
    probes.build(folder/"Prior.wasm",WIDTHS[word],folder)
    if probing:
        return
    library("./slop",word,folder/"Slop.wasm")
    library("./slop",word,folder/"Default.wasm",False)
    if word=="i32":
        events.NUMBERS.mkdir(exist_ok=True,parents=True)
        events.number_sources()
    rust = carry.native_loops(word,folder)
    modules,code = {},{}
    for name in ("Prior",*probes.PROBES,"Slop","Default",*PEERS):
        path = folder/(name+".wasm")
        if name in PEERS:
            path.write_bytes((folder/(name+" loop.wasm")).read_bytes())
        export = rust["batch"] if name=="Rust" else "batch" if name in PEERS else "map.push"
        modules[name] = inspect(path,dict(batch=export),code,int(name not in PEERS))
    meta = dict(previous=BASE,sources=sources(),versions=compilers(),machine=platform.machine(),
                modules=modules,rust=rust)
    for name,data in (("builds",meta),("code",code)):
        (folder/(name+".json")).write_text(json.dumps(data,indent=2)+"\n")


def symbols(name,rust):
    return {k:rust[k] if name=="Rust" else "map.push" if k=="batch" and name not in PEERS else k
            for k in ("reset","recent","batch")}


def study(word,tag,cpu):
    folder = HERE/word
    probing = tag=="probe"
    rust = {} if probing else json.loads((folder/"builds.json").read_bytes())["rust"]
    files = {}
    for name in PROBE if probing else FINAL:
        path = folder/(name.removesuffix(" B")+".wasm")
        files[name] = dict(wasm=path.read_bytes(),base=131072 if name in PEERS else 0,
                           exports=symbols(name,rust))
    dest = folder/tag
    dest.mkdir()
    r.harness = lambda:(SRC/"rolling.js").read_text()
    r.ROWS,r.PASSES = ROWS,1
    r.study(dest,cpu,dict.fromkeys(KEYS,WIDTHS[word]),files,sources())


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--trial",choices=("probe","first","second"))
    cli.add_argument("--cpu",type=int)
    args = cli.parse_args()
    if args.trial and args.cpu is None:
        cli.error("timings require --cpu")
    for word in (list(WIDTHS)[::-1] if args.trial=="second" else WIDTHS):
        if args.trial in (None,"probe"):
            build(word,args.trial=="probe")
        if args.trial:
            study(word,args.trial,args.cpu)
