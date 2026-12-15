"""Compare compiler output and alternate load orders for wide float rows."""
import argparse
import json
import platform

from build import SRC,OUT,run
from counter_memory import identity
import pair_runs as r
from point_build import PEERS,inspect
from scan_build import compilers
from wide_layouts import LAYOUTS,rewrite
from wide_sources import ALL,KEYS,library,peers

BASE = "748a3dda79a98fd225e9b2f69ca88dc6d1a610ac"
HERE = OUT/"wide"
CONTROL = {"Prior copy":"Prior"}
COPIES = {"Copy":"Slop","Prior copy":"Prior","C copy":"C SIMD"}
STUDIES = {
    "layouts":(("Prior",*LAYOUTS,*CONTROL,"Reset"),CONTROL,"Prior",2051,64,("probe","again"),ALL,("node",)),
    "compiled":(("Slop","Prior",*PEERS,*COPIES,"Reset"),COPIES,"Slop",8195,96,("first","second"),KEYS,r.ENGINES),
}


def driver():
    source = (SRC/"points/driver.js").read_text()
    if source.count("base+32*rows+16")!=1:
        raise ValueError("Changed point driver")
    return source.replace("base+32*rows+16","base+256*rows+16")


def sources():
    paths = [*(SRC/f"vectors.{e}.in" for e in ("ts","c","rs","zig")),
             *(SRC/name for name in ("wide_sources.py","wide_layouts.py","wide_build.py","point_sources.py",
                      "point_build.py","points/driver.js","pair_runs.py","filter_runs.py","bench.py",
                      "records.py","vector_code.py","scan_build.py","build.py"))]
    return {**{str(path):identity(path.read_bytes()) for path in paths},"driver":identity(driver().encode())}


def build(study):
    names,copies,reset,_,_,_,keys,_ = STUDIES[study]
    folder = HERE/study
    folder.mkdir(parents=True,exist_ok=True)
    library(folder,keys,HERE/BASE[:7],"Prior")
    if study=="layouts":
        versions = compilers()
        wat = run("wasm2wat",folder/"Prior.wasm")
        for name in LAYOUTS:
            path = folder/(name+".source.wat")
            path.write_text(rewrite(wat,name))
            run("wat2wasm",path,"-o",folder/(name+".wasm"))
    else:
        versions,rust = peers(folder)
        library(folder,keys,"./slop","Slop")
    modules,code,files = {},{},{}
    for name in names:
        origin = copies.get(name,reset if name=="Reset" else name)
        path = folder/(name+".wasm")
        if name!=origin:
            path.write_bytes(files[origin]["wasm"])
        peer = origin in PEERS
        exports = rust if origin=="Rust" else {k:k if peer else "map."+k for k in keys}
        files[name] = dict(wasm=path.read_bytes(),exports=exports,base=131072 if peer else 0)
        modules[name] = meta = inspect(path,exports,code,int(not peer))
        print(name,meta["bytes"],sum(f["instructions"] for f in meta["maps"].values()))
    generated = {path.name:identity(path.read_bytes()) for path in sorted(folder.iterdir())
                 if path.suffix in (".kn",".c",".ts",".rs",".zig")}
    meta = dict(baseline=BASE,versions=versions,machine=platform.machine(),sources=sources(),
                generated=generated,modules=modules)
    (folder/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (folder/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("study",choices=STUDIES)
    cli.add_argument("--trial",help="new session in build/web-bench/wide")
    cli.add_argument("--cpu",type=int,default=0)
    args = cli.parse_args()
    if args.trial and not args.trial.isidentifier():
        cli.error("choose a fresh session name")
    files = build(args.study)
    if args.trial:
        folder = HERE/args.trial
        folder.mkdir()
        r.harness = driver
        _,_,_,r.ROWS,r.PASSES,_,keys,r.ENGINES = STUDIES[args.study]
        r.study(folder,args.cpu,keys,files,sources())
