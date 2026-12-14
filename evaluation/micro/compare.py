"""Local unscored paired CPU experiment. Use --out to collect, omit to replay."""
import argparse
from functools import cache
import gzip
import json
import os
from pathlib import Path
import platform
import random
import time

from . import ROOT, answer, canonical, catalog, digest, fixture, manifest
from . import images, measure
from .candidate import MARKERS, PROJECT
from .probes import extra
from ..builds.archive import recorded_input
from ..contract import require
from ..stats.timings import ratios

BLOCKS, WARMUPS, SEED = 30, 3, 20261213
RAW = f"micro-{images.CURRENT}.json.gz"
ESTIMATES = f"micro-{images.CURRENT}-intervals.json"
BENCH = PROJECT/"bench"
CASES = tuple(c for c in catalog() if c["suite_id"]=="BS-MICRO")
CORE = tuple(c["id"] for c in CASES if c["core_performance_case"])
PEERS = tuple(name for name in images.SOURCES if name != "Kern")


@cache
def requests():
    recipes, vectors, checks = {}, {}, {}
    for case in CASES:
        data = fixture(case)
        key = case["id"]
        recipes[key] = manifest(case,data)["recipe_sha256"]
        if key in CORE:
            vectors[key] = data[0]
        for item, expected in data:
            checks[key+"/"+item.label] = item, expected
    require(len(checks)==103 and len(vectors)==24, "unexpected fixture counts")
    for i,item in enumerate(extra()):
        checks[f"extra/{i}"] = item, answer(item.operation,item.packet)
    return recipes,vectors,checks


def study_sources(files, fresh, archived):
    """Keep archived plan identities separate from each fresh measurement."""
    def content(name):
        if not fresh and name == "../stats/timings.py":
            return recorded_input("evaluation/stats/timings.py")
        if not fresh and name in archived:
            return (ROOT/"history"/archived[name]/name).read_bytes()
        return (ROOT/name).read_bytes()

    return {name: digest(content(name)) for name in files}


def live_collector(scripts):
    # Outside the repository both a copied archive and a fresh trial can
    # occur. Select the collector first, then require the complete plan.
    return scripts.get("compare.py") == digest(Path(__file__).read_bytes())


def plan(revision=images.CURRENT, *, fresh=False):
    require(not fresh or revision == images.CURRENT, "cannot recollect a prior study")
    files = ("compare.py","images.py","measure.py","probes.py","../stats/timings.py")
    recipes,_,checks = requests()
    probes = [[v.operation,digest(v.packet),digest(out)] for k,(v,out) in checks.items()
              if k.startswith("extra/")]
    inputs = images.inputs(revision, fresh=fresh)
    if not fresh:
        path = "bench/rust/Cargo.toml"
        require(path in inputs, "missing Rust manifest")
        inputs[path] = digest(recorded_input(path))
    # The same collector was used from decimal through edges.
    archived = {"compare.py": "lex", "images.py": "edges"} if revision == images.CURRENT else {
        "compare.py": revision, "images.py": revision}
    return dict(**MARKERS, blocks=BLOCKS, warmups=WARMUPS, seed=SEED, recipes=recipes,
                programs=list(images.SOURCES),modes=list(images.MODES),cases=list(CORE),
                flags=dict(kern=images.KERN,c=images.C,cargo=images.CARGO),
                scripts=study_sources(files, fresh, archived),
                inputs=inputs,probes=digest(canonical(probes)))


def schedule():
    rng = random.Random(SEED)
    grid = [(mode,key) for mode in images.MODES for key in CORE]
    names = list(images.SOURCES)
    for block in range(-WARMUPS,BLOCKS):
        for mode,key in rng.sample(grid,len(grid)):
            yield block, mode, key, rng.sample(names,len(names))


def preflight(programs=None):
    # Early envelope failures may return before any preparation marker.
    report = {}
    for mode in images.MODES:
        timed = mode=="prepared"
        row = report[mode] = {name:{} for name in images.SOURCES}
        for key,(item,out) in requests()[2].items():
            if timed and out[0]:
                continue
            wanted = digest(out)
            for name in row:
                row[name][key] = wanted if programs is None else measure.trial(
                    programs[mode][name],item,out,timed)["output"]
    return report


def host():
    cpu = next(line.split(":",1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    return dict(machine=platform.machine(),os=platform.system(),kernel=platform.release(),cpu=cpu,
                affinity=sorted(os.sched_getaffinity(0)),clock=vars(time.get_clock_info("monotonic")),
                libc=list(platform.libc_ver()),python=platform.python_version())


def collect(work):
    info = host()
    require((info["os"],info["machine"])==("Linux","x86_64"), "requires Linux x86-64")
    spec = plan(fresh=True)
    tools = images.tool_info()
    programs = {mode:{n:images.build(work,mode,n) for n in images.SOURCES} for mode in images.MODES}
    built = images.describe(programs)
    checks = preflight(programs)
    print("Preflight passed",flush=True)
    rows = []
    for block,mode,key,names in schedule():
        item,out = requests()[1][key]
        trials = [dict(name=n,**measure.trial(programs[mode][n],item,out,mode=="prepared")) for n in names]
        rows.append(dict(block=block,mode=mode,case=key,trials=trials))
    require(info==host() and spec==plan(fresh=True) and built==images.describe(programs) and tools==images.tool_info(),
            "collection inputs changed")
    return dict(plan=spec,host=info,tools=tools,images=built,checks=checks,rows=rows)


def validate_images(record, frozen, revision):
    if frozen:
        pins = json.loads((ROOT/f"history/{revision}-images.json").read_bytes())
        require(pins==dict(images=record["images"],tools=record["tools"]), "unrecognized builds")
    for mode in images.MODES:
        builds = record["images"][mode]
        require(builds.keys()==images.SOURCES.keys(),"wrong program roster")
        for name,source in images.sources(revision).items():
            code = images.source_text(source,mode)
            require(builds[name]["source"]==digest(code.encode()), "wrong built source")
    if not frozen:
        return
    for name,version in (("Kern",revision),("Previous",images.PREVIOUS[revision])):
        evidence = json.loads((ROOT.parent/f"evidence/micro-{version}.json").read_bytes())
        target = next(t for t in evidence if t["target"]=="x86_64")
        hashes = target["hashes"]
        if name=="Kern" or revision=="fold":
            require(record["tools"]["kern-cross"]["sha256"]==hashes["kern-cross"],"different compiler")
        require(record["images"]["process"][name]==dict(bytes=target["bytes"],
                sha256=hashes["kernels"],source=hashes["kernels.kn"]), "unmatched Kern build")
    if revision != "fold":
        prior_pins = ROOT/"history"/(images.PREVIOUS[revision]+"-images.json")
        old = json.loads(prior_pins.read_bytes())["images"]
        for mode in images.MODES:
            for peer in PEERS:
                prior = old[mode]["Kern" if peer=="Previous" else peer]
                require(record["images"][mode][peer]==prior,"baseline program changed")


def duration(trial,name,mode,wanted):
    require(trial["name"]==name and trial["output"]==wanted,"wrong order or output")
    for key in ("wall_ns","user_us","system_us","maxrss_kib","exit"):
        require(type(trial[key]) is int and trial[key]>=0,"invalid counter")
    wall, section = trial["wall_ns"],trial["prepared_ns"]
    require(trial["exit"]==0 and wall>0,"failed process")
    if mode=="process":
        require(section is None,"unexpected probes")
        return wall
    require(type(section) is int and 0<section<wall,"bad operation duration")
    return section


def cells(record, frozen=True, revision=images.CURRENT):
    fresh = not frozen and live_collector(record["plan"]["scripts"])
    require(canonical(record["plan"])==canonical(plan(revision, fresh=fresh)), "changed comparison plan")
    require(record["host"]["machine"]=="x86_64" and record["host"]["os"]=="Linux","wrong platform")
    validate_images(record,frozen,revision)
    require(record["checks"]==preflight(),"incomplete oracle replay")
    hashes = {k:digest(out) for k,(_,out) in requests()[1].items()}
    paired = {}
    for row,(block,mode,key,order) in zip(record["rows"],schedule(),strict=True):
        require(type(row["block"]) is int and (row["block"],row["mode"],row["case"])==(block,mode,key),
                "changed schedule")
        values = {n:duration(t,n,mode,hashes[key]) for n,t in zip(order,row["trials"],strict=True)}
        if block>=0:
            for peer in PEERS:
                first = "candidate" if order.index("Kern")<order.index(peer) else "baseline"
                paired.setdefault(f"{mode}/{key}/{peer}",[]).append(dict(
                    block=str(block),first=first,candidate_ok=True,baseline_ok=True,
                    candidate=values["Kern"],baseline=values[peer]))
    require(len(paired)==192 and all(len(v)==BLOCKS for v in paired.values()),"incomplete pairs")
    return paired


def estimates(paired,raw):
    return dict(**MARKERS,raw_sha256=digest(raw),**ratios(paired,tuple(paired),core=False))


def read(directory=BENCH, *, revision=images.CURRENT):
    require(revision in images.PREVIOUS, "unknown CPU trial")
    raw_name = f"micro-{revision}.json.gz"
    estimates_name = f"micro-{revision}-intervals.json"
    raw = (directory/raw_name).read_bytes()
    record = json.loads(gzip.decompress(raw))
    paired = cells(record,directory.resolve()==BENCH,revision)
    summary = json.loads((directory/estimates_name).read_bytes())
    require(canonical(summary)==canonical(estimates(paired,raw)),"stale CPU intervals")
    return record,summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path)
    parser.add_argument("--replay",type=Path,default=BENCH)
    images.add_revisions(parser)
    args = parser.parse_args()
    if args.out and args.revision != images.CURRENT:
        parser.error("archived revisions are for replay only")
    if args.out:
        work = args.out.resolve()
        work.mkdir(parents=True)
        record = collect(work)
        raw = gzip.compress(json.dumps(record,separators=(",",":")).encode(),mtime=0)
        with (work/RAW).open("xb") as f:
            f.write(raw)
        summary = estimates(cells(record,False),raw)
        with (work/ESTIMATES).open("x") as f:
            json.dump(summary,f,indent=2)
            f.write("\n")
    else:
        record,summary = read(args.replay.resolve(),revision=args.revision)
    print(len(record["rows"])*len(images.SOURCES),"launches including warmups,",
          summary["family_size"],"unscored paired comparisons")


if __name__=="__main__":
    main()
