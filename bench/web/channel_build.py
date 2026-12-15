"""Rebuild the eight-filter study and the weighted-channel comparison."""
import argparse
import json
import platform
import re
from zipfile import ZipFile

from build import SRC, run
from counter_memory import identity
from records import assemble
import channel_probes as p
import channel_weights as weights
import filter_build as fb
from pair_build import FULL
import pair_runs as r

MOVED = ("C dot moved","C add moved")
ALL = (*FULL[:-2],*p.previous.EXTRA,*weights.EXTRA,*MOVED,"Copy","Reset")
TESTS = {"first":FULL,"second":FULL,"matched":ALL,"repeat":ALL}
SELECTED = "Preload"
OTHERS = (*p.CANDIDATES,*(name for name in weights.CANDIDATES if name!=SELECTED))


def sources():
    return {**weights.sources(),"channel_build.py":identity((SRC/"channel_build.py").read_bytes())}


def move_literals(folder,name):
    # Give Clang the same preheader as Slop. Leave every other instruction
    # alone, including the separate remainder handling chosen by Clang.
    base = folder/(name.removesuffix(" moved")+".wasm")
    wat = run("wasm2wat",base)
    if assemble(folder/"Roundtrip.wasm",wat)!=base.read_bytes():
        raise ValueError("Changed C round trip")
    start = wat.index("loop ")
    stop = wat.index("v128.store",start)
    before = wat[:start]
    locals_ = "(local i32 i32 i32 v128 i32)"
    setup = []
    def move(match):
        slot = str(7+len(setup))
        setup.append(match[0]+" local.set "+slot+"\n")
        return "local.get "+slot
    loop = re.sub(r"v128[.]const i32x4(?: 0x[0-9a-f]{8}){4}",move,wat[start:stop])
    if before.count(locals_)!=1 or len(setup)!=(3 if name=="C dot moved" else 4):
        raise ValueError("C preheader changed")
    before = before.replace(locals_,locals_[:-1]+" v128"*len(setup)+")")
    return assemble(folder/(name+".wasm"),before+"".join(setup)+loop+wat[stop:])


def build():
    folder = p.HERE/"compiled"
    folder.mkdir(exist_ok=True,parents=True)
    probes = weights.variants()
    packed = r.library(folder/"Slop.wasm","./slop")
    with ZipFile("docs/downloads/slop-web.zip") as sdk:
        if packed!=sdk.read("slop-web/filters-batch-simd.wasm") or packed!=probes[SELECTED]["wasm"]:
            raise ValueError("SDK, compiler and selected probe must agree")
    (folder/"Original.wasm").write_bytes(probes["Original"]["wasm"])
    old = fb.HERE
    try:
        fb.HERE = folder
        rust = fb.build_peers()
        modules,code,files = {},{},{}
        for name in ALL[:-2]:
            slop = name in ("Slop","Original")
            exports = {k:"map."+k if slop else k for k in fb.ARITY}
            if name=="Rust":
                exports = rust
            if name in p.previous.EXTRA:
                exports = p.previous.build_c(folder,name)
            if name in weights.EXTRA:
                exports = weights.build_c(folder,name)
            if name in MOVED:
                move_literals(folder,name)
                exports = {p.KEY:"dot_channels"}
            modules[name] = fb.inspect(name,exports,code)
            raw = (folder/(name+".wasm")).read_bytes()
            files[name] = dict(wasm=raw,base=0 if slop else 131072,exports=exports)
        files["Copy"] = files["Reset"] = files["Slop"]
        fb.HERE = p.HERE/"variants"
        for name in OTHERS:
            modules[name] = fb.inspect(name,probes[name]["exports"],code)
    finally:
        fb.HERE = old
    data = dict(previous=p.BASE,machine=platform.machine(),versions=fb.compilers(),sources=sources(),modules=modules)
    for name,module in modules.items():
        print(name,module["bytes"],module["maps"][p.KEY]["instructions"],flush=True)
    (folder/"builds.json").write_text(json.dumps(data,indent=2)+"\n")
    (folder/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu",type=int)
    cli.add_argument("--trials",nargs="+",choices=TESTS,default=list(TESTS))
    args = cli.parse_args()
    files = build()
    if args.cpu is not None:
        for tag in args.trials:
            folder = p.HERE/tag
            folder.mkdir(exist_ok=True)
            cases = fb.ARITY if TESTS[tag]==FULL else {p.KEY:3}
            r.study(folder,args.cpu,cases,{k:files[k] for k in TESTS[tag]},sources())
