"""Add the released four-row path and a control to the byte map trial."""
import argparse
import json

import byte_build as b
from build import OUT, SRC, run
from counter_memory import identity
import pair_runs as r

BASE = "02fe899d53846c222723b1f0c30b6a482ab3f677"
HERE = OUT/"byte-predicates"
COMPILED = HERE/"compiled"
COPIES = {**b.COPIES,"Prior copy":"Prior"}
NAMES = (*b.NAMES, "Prior", "Prior copy")


def sources():
    return {**b.sources(),"predicate_build.py":identity((SRC/"predicate_build.py").read_bytes())}


def build():
    b.COMPILED = COMPILED
    files = b.compile_all()
    meta = json.loads((COMPILED/"builds.json").read_text())
    code = json.loads((COMPILED/"code.json").read_text())
    previous = json.loads((SRC/"history/byte-maps/builds.json").read_text())
    flags = ["--target","wasm32","--batch","--no-solver","--simd"]
    for key in b.KEYS:
        flags.extend(["--export",key+":u8"])
    path = COMPILED/"Prior.wasm"
    run(HERE/BASE[:7],"build",b.fb.SLOP,*flags,"-o",path)
    for name in ("Prior","Prior copy"):
        module = COMPILED/(name+".wasm")
        if name!="Prior":
            module.write_bytes(path.read_bytes())
        files[name] = {**files["Slop"],"wasm":module.read_bytes()}
        entry = b.fb.inspect(name,files[name]["exports"],code)
        if entry!=previous["modules"]["Slop"]:
            raise ValueError("Could not reproduce previous Slop module and listings")
        meta["modules"][name] = entry
    meta.update(baseline=BASE,sources=sources())
    (COMPILED/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (COMPILED/"code.json").write_text(json.dumps(code,separators=(",",":"))+"\n")
    return files


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trial",help="new local directory below build/web-bench/byte-predicates")
    parser.add_argument("--cpu",type=int,default=0)
    args = parser.parse_args()
    if args.trial and not args.trial.isidentifier():
        parser.error("use a new session name without path components")
    files = build()
    if args.trial:
        folder = HERE/args.trial
        folder.mkdir()
        r.harness = lambda: (b.SOURCE/"driver.js").read_text()
        r.study(folder,args.cpu,b.KEYS,files,sources())
