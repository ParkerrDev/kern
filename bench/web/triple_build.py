"""Rebuild and compare the original filter set and two direct C shuffle layouts."""
import argparse
import json
import platform
from zipfile import ZipFile

from build import SRC, run
from counter_memory import identity
import filter_build as fb
from pair_build import FULL
import pair_runs as r
import triple_probes as p

EXTRA = ("C transpose","C overlap")
ALL = (*FULL[:-2],*EXTRA,"Copy","Reset")
TESTS = {"first":FULL, "second":FULL, "matched":ALL, "repeat":ALL}


def sources():
    return {**p.sources(), **{k:identity((SRC/k).read_bytes()) for k in
            ("pair_build.py","triple_build.py","triple_rows.c")}}


def build_c(folder,name):
    args = ["clang","--target=wasm32","-ffreestanding","-msimd128","-O3"]
    if name=="C transpose":
        args.append("-DTRANSPOSE")
    for mode,suffix in (("-S",".s"),("-c",".o")):
        run(*args,mode,SRC/"triple_rows.c","-o",folder/(name+suffix))
    exports = {k:"triple_"+k for k in p.KEYS}
    run("wasm-ld","--no-entry","--strip-all",*("--export="+e for e in exports.values()),
        folder/(name+".o"),"-o",folder/(name+".wasm"))
    return exports


def build():
    folder = p.HERE/"compiled"
    folder.mkdir(exist_ok=True,parents=True)
    p.original(folder)
    packed = r.library(folder/"Slop.wasm","./slop")
    with ZipFile("docs/downloads/slop-web.zip") as sdk:
        if sdk.read("slop-web/filters-batch-simd.wasm")!=packed:
            raise ValueError("Wrong packaged filter module")
    if packed!=p.variants()["Overlap"]["wasm"]:
        raise ValueError("Compiler differs from the selected probe")
    previous = fb.HERE
    try:
        fb.HERE = folder
        rust = fb.build_peers()
        files,modules,code = {},{},{}
        for name in ALL:
            if name in ("Copy","Reset"):
                files[name] = files["Slop"]
                continue
            peer = name in (*fb.PEERS,*EXTRA)
            exports = {k:k if peer else "map."+k for k in fb.ARITY}
            if name in EXTRA:
                exports = build_c(folder,name)
            if name=="Rust":
                exports = rust
            modules[name] = fb.inspect(name,exports,code)
            files[name] = dict(wasm=(folder/(name+".wasm")).read_bytes(),base=131072 if peer else 0,exports=exports)
            print(name,modules[name]["bytes"],*[modules[name]["maps"][k]["instructions"] for k in p.KEYS],flush=True)
        for name in ("Split","Transpose"):
            fb.HERE = p.HERE/"variants"
            modules[name] = fb.inspect(name,{k:"map."+k for k in p.KEYS},code)
    finally:
        fb.HERE = previous
    data = dict(previous=p.BASE,machine=platform.machine(),versions=fb.compilers(),sources=sources(),modules=modules)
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
        for trial in args.trials:
            folder = p.HERE/trial
            folder.mkdir(exist_ok=True,parents=True)
            cases = fb.ARITY if TESTS[trial]==FULL else p.KEYS
            r.study(folder,args.cpu,cases,{n:files[n] for n in TESTS[trial]},sources())
