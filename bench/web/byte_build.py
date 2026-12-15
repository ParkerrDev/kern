"""Compile the byte filters and inspect the exact modules used for timing."""
import argparse
import json
import platform
from zipfile import ZipFile

from build import OUT, SRC, run
from counter_memory import identity
import filter_build as fb
import pair_runs as r
from scan_build import compilers

HERE = OUT/"byte-maps"
COMPILED = HERE/"compiled"
SOURCE = SRC/"bytes"
KEYS = {key:n for key,n in fb.ARITY.items() if not key.endswith("64")}
COPIES = {"Copy":"Slop", "Scalar copy":"Scalar", "C copy":"C SIMD"}
NAMES = ("Slop", "Scalar", *fb.PEERS, *COPIES, "Reset")


def sources():
    paths = [fb.SLOP, SOURCE/"driver.js", *(SOURCE/("filters."+ext) for ext in ("rs","zig","ts","c")),
             *(SRC/path for path in ("byte_build.py","filter_build.py","pair_runs.py","filter_runs.py",
                                     "bench.py","scan_build.py","vector_code.py","records.py"))]
    return {str(p):identity(p.read_bytes()) for p in paths}


def slop():
    flags = ["--target", "wasm32", "--batch", "--no-solver"]
    for key in KEYS:
        flags.extend(["--export",key+":u8"])
    with ZipFile("docs/downloads/slop-web.zip") as sdk:
        for name,suffix in (("Scalar",""),("Slop","-simd")):
            path = COMPILED/(name+".wasm")
            run("./slop","build",fb.SLOP,*flags,*(["--simd"] if suffix else []),"-o",path)
            if path.read_bytes()!=sdk.read("slop-web/filters-batch-u8"+suffix+".wasm"):
                raise ValueError("Byte library differs from the SDK")


def compile_all():
    COMPILED.mkdir(parents=True,exist_ok=True)
    slop()
    # Reuse the signed study's exact compiler flags and disassembler with
    # byte sources. The setup is local to this standalone build process.
    fb.HERE, fb.SRC, fb.ARITY = COMPILED, SOURCE, KEYS
    rust = fb.build_peers()
    modules, files, code = {}, {}, {}
    for name in NAMES:
        original = COPIES.get(name, "Slop" if name=="Reset" else name)
        if original!=name:
            (COMPILED/(name+".wasm")).write_bytes(files[original]["wasm"])
        exports = rust if name=="Rust" else {k:k if original in fb.PEERS else "map."+k for k in KEYS}
        modules[name] = fb.inspect(name,exports,code)
        files[name] = dict(wasm=(COMPILED/(name+".wasm")).read_bytes(),exports=exports,
                           base=131072 if original in fb.PEERS else 0)
        print(name,modules[name]["bytes"],*(m["instructions"] for m in modules[name]["maps"].values()))
    for copy,original in COPIES.items():
        if modules[copy]!=modules[original]:
            raise ValueError("Identical binary produced different machine code")
    meta = dict(versions=compilers(),machine=platform.machine(),sources=sources(),modules=modules)
    (COMPILED/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (COMPILED/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",type=str,help="new local session directory below build/web-bench/byte-maps")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = compile_all()
    if args.trial:
        folder = HERE/args.trial
        folder.mkdir()
        r.harness = lambda: (SOURCE/"driver.js").read_text()
        r.study(folder,args.cpu,KEYS,files,sources())
