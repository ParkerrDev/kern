"""Replay the signed median selection experiments and both peer comparisons."""
import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median

from build import SRC
from counter_memory import identity
import filter_report as previous
import pair_build as build
import pair_probes as probes
import pair_runs as r
from scan_report import table

ROOT = SRC / "history/median-pairs"
TRIALS = {**probes.TRIALS, **build.TESTS}
FILES = ("builds.json","code.json",*(s+".json" for s in TRIALS))
MARK = "<!-- median-pairs results -->\n\n"
WIDE = "median64"
MODULE = "filters-batch-simd.wasm"


def read(path):
    return json.loads(path.read_bytes())


def check_sdk(modules):
    archive = ROOT.parent/r.BASE[:7]
    prior = read(archive/"footprint.json")["current"]["modules"]
    # This study measured the SIMD library shipped in b6633f2.
    released = ROOT.parent/"b6633f2"
    sdk = read(released/"footprint.json")["current"]
    if sdk["sha256"]!="5ae9cecd9268634265654b2298afe9467cbf0f6ca6eb9c810e58f24bea8cd3cc":
        raise ValueError("Changed b6633f2 SDK")
    check_sdk_change(modules,prior,sdk["modules"],archive,released)


def check_sdk_change(modules,prior,current,archive,released):
    for a,b in ((prior,current), (read(archive/"sdk-v8.json")["runs"]["current"],
                                  read(released/"sdk-v8.json")["runs"]["current"])):
        if a.keys()!=b.keys() or [k for k in a if a[k]!=b[k]]!=[MODULE]:
            raise ValueError("Unexpected SDK change")
        if a[MODULE]["sha256"]!=modules["Original"]["sha256"] or b[MODULE]["sha256"]!=modules["Slop"]["sha256"]:
            raise ValueError("Filter measurements differ from distributed modules")
    if current[MODULE]["bytes"]!=modules["Slop"]["bytes"]:
        raise ValueError("Incorrect SIMD length")


def check_build(meta,code):
    old = read(r.ARCHIVE/"builds.json")
    modules = meta["modules"]
    if (meta["sources"]!=build.sources() or meta["previous"]!=r.BASE or meta["versions"]!=old["versions"]
            or meta["machine"]!=old["machine"] or tuple(modules)!=build.ALL[:-2]):
        raise ValueError("Changed build or sources")
    for name in ("Original",*r.fb.PEERS):
        if modules[name]!=old["modules"]["Slop" if name=="Original" else name]:
            raise ValueError("Changed reference program or machine code")
    for key in r.fb.ARITY:
        if (modules["Slop"]["maps"][key]!=modules["Original"]["maps"][key]) != (key==WIDE):
            raise ValueError("Unexpected change to filter loop")
    check_sdk(modules)
    for name,meta in modules.items():
        if tuple(meta["maps"])!=((WIDE,) if name in build.RANK else tuple(r.fb.ARITY)):
            raise ValueError("Unexpected map set")
        for key,fn in meta["maps"].items():
            if key==WIDE and name in (*build.RANK,"Slop") and fn["vectors"]!=1:
                raise ValueError("Expected packed store")
    check_listings(modules,code)


def check_listings(modules,code):
    seen = set()
    for meta in modules.values():
        for fn in meta["maps"].values():
            digest = fn["listing"]
            lines = code.get(digest,[])
            if not lines or sha256(("\n".join(lines)+"\n").encode()).hexdigest()!=digest:
                raise ValueError("Changed optimized code")
            if not 0<=int(lines[-1].split()[0],16)<fn["instructions"]:
                raise ValueError("Invalid instruction count")
            seen.add(digest)
    if seen!=code.keys():
        raise ValueError("Unused listing")


def spec(ref):
    exports = {k:v["export"] for k,v in ref["maps"].items()}
    return dict(bytes=ref["bytes"],sha256=ref["sha256"],base=0 if WIDE in exports and
                exports[WIDE].startswith("map.") else 131072,exports=exports)


def check_programs(tag,data,modules,rebuilt):
    recorded = data["modules"]
    if tuple(recorded)!=TRIALS[tag]:
        raise ValueError("Missing implementation")
    if tag not in probes.TRIALS:
        for name,ref in recorded.items():
            if ref!=spec(modules["Slop" if name in ("Copy","Reset") else name]):
                raise ValueError("Measurement does not match the build")
        return
    old = read(r.ARCHIVE/"builds.json")["modules"]
    if len({v["sha256"] for v in recorded.values()})!=len(recorded)-2:
        raise ValueError("Repeated probe")
    if recorded["Original"]!=recorded["Copy"] or recorded["Original"]!=recorded["Reset"]:
        raise ValueError("Changed probe controls")
    if (recorded["Original"]["sha256"]!=old["Slop"]["sha256"]
            or recorded["Scalar"]["sha256"]!=old["Prior"]["sha256"]
            or (tag==WIDE and recorded["ShuffleRank"]["sha256"]!=modules["Slop"]["sha256"])):
        raise ValueError("Changed baseline or selected probe")
    files = probes.variants(tag)[1] if rebuilt else None
    for name,ref in recorded.items():
        if ref["base"]!=0 or ref["exports"]!={tag:"map."+tag}:
            raise ValueError("Wrong probe ABI")
        if files and ref!=dict(**identity(files[name]["wasm"]),base=0,exports=files[name]["exports"]):
            raise ValueError("Rebuilt probe changed")


def check_run(tag,data,modules,versions,rebuilt=False):
    names = TRIALS[tag]
    keys = (tag,) if tag in probes.TRIALS else ((WIDE,) if names==build.ALL else tuple(r.fb.ARITY))
    sources = probes.sources() if tag in probes.TRIALS else build.sources()
    check_schedule(data,versions,names,keys,sources)
    check_programs(tag,data,modules,rebuilt)


def check_schedule(data,versions,names,keys,sources):
    if (data["sources"]!=sources or (data["rows"],data["passes"])!=(r.ROWS,r.PASSES) or tuple(data["engines"])!=r.SIDES
            or data["orders"]!={s:r.orders(names,i) for i,s in enumerate(r.SIDES)}):
        raise ValueError("Changed protocol")
    host = data["conditions"]
    if (len(data["affinity"])!=1 or host["samples"]<2 or host["acceptance"]!="NOT_RUN"
            or not isinstance(host["risks"],list) or not isinstance(host["gaps"],list)):
        raise ValueError("Missing host observations")
    n = len(names)
    for i,side in enumerate(r.SIDES):
        step = -1 if i else 1
        tests = data["engines"][side]
        if tuple(tests)!=r.ENGINES[::step]:
            raise ValueError("Wrong engine order")
        for engine,trial in tests.items():
            if not trial["version"] or versions.setdefault(engine,trial["version"])!=trial["version"]:
                raise ValueError("Engine changed")
            if tuple(trial["creation"])!=names[::step] or tuple(trial["results"])!=keys[::step]:
                raise ValueError("Order changed")
            for key,row in trial["results"].items():
                words = r.ROWS*r.fb.ARITY[key]*(2 if key.endswith("64") else 1)+4
                if row["checkedWords"]!=words*n*(n+2) or tuple(row["samples"])!=names[::step]:
                    raise ValueError("Missing checks or samples")
                for times in row["samples"].values():
                    if len(times)!=n or any(type(t) not in (float,int) or not isfinite(t) or t<0 for t in times):
                        raise ValueError("Invalid time")


def read_archive(root,files,compiled,rebuilt):
    manifest = "".join(f"{sha256((root/f).read_bytes()).hexdigest()}  {f}\n" for f in files)
    if (root/"SHA256SUMS").read_text()!=manifest:
        raise ValueError("Changed comparison archive")
    meta,code = [read(root/f) for f in files[:2]]
    if rebuilt and any((root/f).read_bytes()!=(compiled/f).read_bytes() for f in files[:2]):
        raise ValueError("Changed rebuild")
    return meta,code


def validate(root=ROOT,rebuilt=False):
    meta,code = read_archive(root,FILES,r.HERE/"compiled",rebuilt)
    check_build(meta,code)
    trials = {tag:read(root/(tag+".json")) for tag in TRIALS}
    versions = {}
    for tag,data in trials.items():
        check_run(tag,data,meta["modules"],versions,rebuilt)
    if len({v["affinity"][0] for v in trials.values()})!=1:
        raise ValueError("Different CPUs")
    for a,b in (("first","second"),("matched","repeat")):
        if trials[a]["engines"]==trials[b]["engines"]:
            raise ValueError("Duplicated run")
    return meta,code,trials,versions


def groups(trials,engine,key,matched):
    for tag in (("matched","repeat") if matched else ("first","second")):
        yield from previous.windows([trials[tag]],engine,key)


def verdict(schedules,other):
    results = []
    for m in schedules:
        fastest = min(m[k] for k in other)
        gap = max(abs(m["Slop"]-m["Copy"]),abs(m["C"]-m["C++"]))
        delta = fastest-m["Slop"]
        results.append("tie" if delta==0 else "uncertain" if abs(delta)<=gap else "lead" if delta>0 else "loss")
    return results[0] if len(set(results))==1 else "uncertain"


def comparisons(trials):
    for engine,label in previous.LABELS.items():
        full = list(groups(trials,engine,WIDE,False))
        matched = list(groups(trials,engine,WIDE,True))
        yield [label, verdict(full,["Original"]),verdict(full,r.fb.PEERS),
               verdict(matched,(*r.fb.PEERS,*build.RANK)),
               *[f'{100*(m["Slop"]/m["Original"]-1):+.1f}%' for m in full]]


def full_results(trials):
    for key in r.fb.ARITY:
        row = [key]
        for engine in r.ENGINES:
            full = list(groups(trials,engine,key,False))
            row.append(verdict(full,["Original"])+" / "+verdict(full,r.fb.PEERS))
        yield row


def measurements(trials,tag,key):
    names = TRIALS[tag]
    rows = []
    for engine,label in previous.LABELS.items():
        for side,row in zip(r.SIDES,previous.windows([trials[tag]],engine,key),strict=True):
            rows.append([label,side,*[round(row[n],4) for n in names]])
    return table(["Engine","Order",*names],rows)


def machine(meta,code):
    rows = []
    for name,mod in meta["modules"].items():
        if name=="C++":
            continue
        fn = mod["maps"][WIDE]
        ops = [l.split()[1] for l in code[fn["listing"]]]
        rows.append([name,mod["bytes"],fn["instructions"],
                     *[ops.count(op) for op in ("vpcmpgtq","vpinsrq","vpblendw","vpalignr","vpxor")]])
    return table(["Build","Wasm bytes","Loop bytes","vpcmpgtq","vpinsrq","vpblendw","vpalignr","vpxor"],rows)


def render(root=ROOT,rebuilt=False):
    meta,code,trials,versions = validate(root,rebuilt)
    parts = ["## Median results",
             "The first two comparisons use the full runs. The third includes the two additional C loops in "
             "the median-only runs. A lead or loss must survive both orders in both runs. In each schedule the "
             "difference must exceed the larger of the two absolute gaps between identical programs "
             "(Slop and Copy, C and C++). A tie requires equality in all four schedules. Remaining cases "
             "are uncertain. This descriptive rule gives no confidence interval.",
             "The percentages show the change in time from c8d9b23 in the full runs. F means forward and "
             "R means reverse. Negative values mean less time.",
             table(["Engine","vs c8d9b23","vs original peers","vs expanded peers","1 F","1 R","2 F","2 R"],
                   list(comparisons(trials))),
             "## All eight filters",
             "Each cell gives the result against c8d9b23 followed by the result against the fastest original "
             "peer per schedule. Seven filters retained the previous Wasm bodies and optimized Node listings. "
             "Their timing differences provide a check on variation.",
             table(["Filter",*previous.LABELS.values()],list(full_results(trials))),
             "## Optimized Node code",
             "Module bytes cover all eight functions except in C lanes and C shuffle, which export only the median. "
             "Loop bytes and instruction counts cover the whole optimized median export, including loop copies and "
             "tails. They exclude separate callees. V8 may unroll different loops by different factors. "
             "C and C++ emitted identical binaries.",
             machine(meta,code),
             "## Medians in milliseconds",
             "Each entry includes 32 copies and calls over 131,075 rows, except Reset which only copies. "
             "Original is c8d9b23. Scalar is the same source without SIMD. Copy duplicates Original for the "
             "probes and Slop in the compiled tests. Each block ends with a complete output and suffix check."]
    for tag,title in (("first","Full run 1"),("second","Full run 2"),("matched","Expanded peers 1"),
                      ("repeat","Expanded peers 2"),(WIDE,"Median probes"),("choose64","Mask selection probes")):
        parts += ["### "+title, measurements(trials,tag,"choose64" if tag=="choose64" else WIDE)]
    rows = []
    for tag,trial in trials.items():
        host = trial["conditions"]
        rows.append([f"[{tag}](history/median-pairs/{tag}.json)",len(TRIALS[tag]),trial["affinity"][0],
                     host["samples"],", ".join(host["risks"]) or "None recorded"])
    parts += ["## Run conditions",
              ", ".join(previous.LABELS[e]+" "+versions[e] for e in r.ENGINES)+". "
              "Local observations only. Each observation file records gaps in monitoring coverage. "
              "No external acceptance test ran.",
              table(["Raw data","Entries per round","CPU","Samples","Flags"],rows)]
    return "\n\n".join(parts)


def published():
    parts = (SRC/"median-pairs.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Median comparison tables changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
