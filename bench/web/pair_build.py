"""Compare the previous and current checked maps with direct Wasm exports."""
import argparse
import json
import platform
from zipfile import ZipFile

from build import SRC, run
from counter_memory import identity
import filter_build as fb
import pair_runs as r
import pair_probes as probes

RANK = ("C lanes","C shuffle")
FULL = ("Slop","Original",*fb.PEERS,"Copy","Reset")
ALL = (*FULL[:-2],*RANK,"Copy","Reset")
TESTS = {"first":FULL, "second":FULL, "matched":ALL, "repeat":ALL}


def sources():
    return {**probes.sources(), **{key:identity((SRC/key).read_bytes())
            for key in ("pair_build.py","pair_rank.c")}}


def rank_peers(folder):
    for name in RANK:
        args = ["clang", "--target=wasm32", "-ffreestanding", "-msimd128", "-O3", "-DEXPLICIT"]
        if name=="C shuffle":
            args.append("-DSHUFFLE")
        for mode,suffix in (("-S",".s"),("-c",".o")):
            run(*args,mode,SRC/"pair_rank.c","-o",folder/(name+suffix))
        run("wasm-ld", "--no-entry", "--strip-all", "--export=ranked", folder/(name+".o"),
            "-o", folder/(name+".wasm"))


def build():
    folder = r.HERE / "compiled"
    folder.mkdir(exist_ok=True,parents=True)
    old = r.original(folder)
    packed = r.library(folder/"Slop.wasm", "./slop")
    with ZipFile("docs/downloads/slop-web.zip") as sdk:
        if (sdk.read("slop-web/filters-batch-simd.wasm")!=packed
                or sdk.read("slop-web/filters-batch.wasm")!=old["Scalar"]):
            raise ValueError("Wrong packaged named filters")
    if packed!=probes.variants("median64")[1]["ShuffleRank"]["wasm"]:
        raise ValueError("Compiler differs from the selected probe")
    previous = fb.HERE
    try:
        fb.HERE = folder
        rust = fb.build_peers()
        rank_peers(folder)
        files,modules,code = {},{},{}
        for name in ALL:
            if name in ("Copy","Reset"):
                files[name] = files["Slop"]
                continue
            peer = name in (*fb.PEERS,*RANK)
            exports = {k:k if peer else "map."+k for k in fb.ARITY}
            if name in RANK:
                exports = {"median64":"ranked"}
            if name=="Rust":
                exports = rust
            modules[name] = fb.inspect(name,exports,code)
            files[name] = dict(wasm=(folder/(name+".wasm")).read_bytes(),base=131072 if peer else 0,exports=exports)
            fn = modules[name]["maps"]["median64"]
            print(name,modules[name]["bytes"],fn["instructions"],fn["vectors"],flush=True)
    finally:
        fb.HERE = previous
    data = dict(previous=r.BASE,machine=platform.machine(),versions=fb.compilers(),sources=sources(),modules=modules)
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
            folder = r.HERE/trial
            folder.mkdir(exist_ok=True,parents=True)
            keys = fb.ARITY if TESTS[trial]==FULL else {"median64":3}
            r.study(folder,args.cpu,keys,{n:files[n] for n in TESTS[trial]},sources())
