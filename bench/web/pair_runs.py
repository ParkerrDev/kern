"""Run the original filter harness with the base address explicit per module."""
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import OUT, SRC, run
from counter_memory import identity
from count import encoded
import filter_build as fb
from filter_runs import ROWS, PASSES, SIDES, ENGINES

HERE = OUT / "median-pairs"
BASE = "c8d9b23ce757dd292e5f2195b35c45e3788d372d"
ARCHIVE = SRC / "history/named-simd"


def harness():
    source = (SRC/"filters.js").read_text()
    old = "['Slop','Prior','Copy','Reset'].includes(name) ? 0 : 131072"
    if source.count(old)!=1:
        raise ValueError("Changed filter harness")
    return source.replace(old, "files[name].base")


def sources():
    return {**fb.sources(), "pair_runs.py":identity((SRC/"pair_runs.py").read_bytes()),
            "driver.js":identity(harness().encode())}


def library(path, compiler, simd=True):
    flags = ["--target", "wasm32", "--batch", "--no-solver"]
    for key in fb.ARITY:
        flags.extend(["--export", key if key.endswith("64") else key+":i32"])
    run(compiler, "build", fb.SLOP, *flags, *(["--simd"] if simd else []), "-o", path)
    return path.read_bytes()


def original(folder):
    old = json.loads((ARCHIVE/"builds.json").read_text())["modules"]
    result = {}
    for name, label in (("Original","Slop"), ("Scalar","Prior")):
        data = library(folder/(name+".wasm"), HERE/BASE[:7], name=="Original")
        if identity(data)["sha256"] != old[label]["sha256"]:
            raise ValueError("Changed previous compiler output")
        result[name] = data
    return result


def orders(names, reverse):
    n = len(names)
    if n%2 or len(set(names))!=n:
        raise ValueError("Need even count with unique names")
    offsets = [i//2+1 if i%2 else -(i//2) for i in range(n)]
    schedule = [[names[(i+j)%n] for j in offsets] for i in range(n)]
    return [order[::-1] for order in schedule[::-1]] if reverse else schedule


def study(folder, cpu, cases, files, fingerprint):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = folder / "host.json"
    script = (folder/"driver.js").resolve()
    script.write_text(harness())
    names = list(files)
    specs = {k:{**identity(v["wasm"]),"base":v["base"],"exports":v["exports"]} for k,v in files.items()}
    programs = {k:{**v, "wasm":encoded(v["wasm"])} for k,v in files.items()}
    results = {}
    available = os.sched_getaffinity(0)
    print(*names,flush=True)
    try:
        with Capture(log, exclude=[cpu]) as session:
            os.sched_setaffinity(0,[cpu])
            for i,side in enumerate(SIDES):
                results[side] = {}
                payload = dict(files={n:programs[n] for n in names[::-1]} if i else programs,
                               rows=ROWS, passes=PASSES, arity=cases, reverse=bool(i), orders=orders(names,i))
                for j,engine in enumerate(ENGINES[::-1] if i else ENGINES):
                    with session.trial("web", folder.name, i*len(ENGINES)+j):
                        data = measure(engine,payload,script)
                        results[side][engine] = data
                        for key,row in data["results"].items():
                            print(side, engine, key, *(round(median(row["samples"][n]),3) for n in names),flush=True)
    finally:
        os.sched_setaffinity(0,available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples","risks","gaps","review","acceptance")}
    data = dict(sources=fingerprint, rows=ROWS, passes=PASSES, affinity=[cpu], conditions=conditions,
                engines=results, orders={s:orders(names,i) for i,s in enumerate(SIDES)}, modules=specs)
    (folder/"runs.json").write_text(json.dumps(data,separators=(",",":"))+"\n")
