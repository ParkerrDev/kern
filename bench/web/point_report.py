"""Replay the coordinate layout probes and the four packed SDK comparisons."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import re
from math import isfinite
from pathlib import Path
from statistics import geometric_mean,median

from build import SRC
import byte_report as old
from filter_report import LABELS,windows
import footprint
from pair_report import check_listings,read
import point_build as b
from scan_report import table

ROOT = SRC/"history/points"
MARK = "<!-- point results -->\n\n"
HASHES = dict(xyz32=2981788631,xyzw32=2565058208,xyz64=3951839486,xyzw64=1298967831)


def files():
    for study,(_,_,_,_,tags) in b.STUDIES.items():
        for name in ("builds.json","code.json"):
            yield study+"-"+name,b.HERE/study/name
        for tag in tags:
            yield tag+".json",b.HERE/tag/"runs.json"


def manifest(root):
    return "".join(f"{sha256((root/name).read_bytes()).hexdigest()}  {name}\n" for name,_ in files())


def normalize(build,code,mask_names=("C","C++","Rust","Zig")):
    # V8 loads two process-local masks through r10. Only accept the observed
    # offsets and the immediately following vector AND. Preserve immediates.
    check_listings(build["modules"],code)
    normalized = {}
    for name,meta in build["modules"].items():
        for key,fn in meta["maps"].items():
            lines = code[fn["listing"]].copy()
            if name in mask_names:
                tail = "110" if key.endswith("32") else "130"
                pattern = r"([0-9a-f]+ REX.W movq r10,)0x[0-9a-f]{9}"+tail
                positions = [i for i,line in enumerate(lines) if re.fullmatch(pattern,line)]
                if len(positions)!=1:
                    raise ValueError("Unexpected mask address")
                i = positions[0]
                if i+1>=len(lines) or not re.fullmatch(r"[0-9a-f]+ vandps xmm\d+,xmm\d+,\[r10\]",lines[i+1]):
                    raise ValueError("Unexpected use of mask address")
                lines[i] = re.sub(pattern,r"\1<mask+0x"+tail+">",lines[i])
            fn["listing"] = sha256(("\n".join(lines)+"\n").encode()).hexdigest()
            normalized[fn["listing"]] = lines
    return build,normalized


def rebuilt_data(study):
    folder = b.HERE/study
    return normalize(read(folder/"builds.json"),read(folder/"code.json"))


def archive(root):
    root.mkdir(parents=True)
    for study,(_,_,_,_,tags) in b.STUDIES.items():
        build,code = rebuilt_data(study)
        (root/(study+"-builds.json")).write_text(json.dumps(build,indent=2)+"\n")
        (root/(study+"-code.json")).write_text(json.dumps(code,separators=(",",":"))+"\n")
        for tag in tags:
            (root/(tag+".json")).write_bytes((b.HERE/tag/"runs.json").read_bytes())
    (root/"SHA256SUMS").write_text(manifest(root))


def load_build(root,study,rebuilt):
    paths = [root/(study+"-"+file) for file in ("builds.json","code.json")]
    build,code = map(read,paths)
    if rebuilt and (build,code)!=rebuilt_data(study):
        raise ValueError("Build or listing changed")
    names,copies,reset,_,_ = b.STUDIES[study]
    modules = build["modules"]
    if (tuple(modules)!=names or build["baseline"]!=b.BASE or build["sources"]!=b.sources()
            or build["machine"]!="x86_64" or set(build["generated"])!=
            {"points.c","explicit.c","points.rs","explicit.ts","explicit.zig"}):
        raise ValueError("Changed inputs")
    controls = {**copies,"Reset":reset}
    if study=="compiled":
        controls["C++"] = "C"
    if any(modules[k]!=modules[v] for k,v in controls.items()):
        raise ValueError("Controls differ")
    if len({m["sha256"] for m in modules.values()})!=len(names)-len(controls):
        raise ValueError("Unexpected duplicate")
    for name,meta in modules.items():
        vector = int(controls.get(name,name)!="Prior")
        if tuple(meta["maps"])!=tuple(b.KEYS) or any(v["vectors"]!=vector for v in meta["maps"].values()):
            raise ValueError("Unexpected coordinate maps")
    check_listings(modules,code)
    return build


def check_paths(layouts,compiled,sdk):
    if layouts["versions"]!=compiled["versions"] or layouts["generated"]!=compiled["generated"]:
        raise ValueError("Compiler or source changed")
    a,c = layouts["modules"],compiled["modules"]
    if any(a[k]!=c[k] for k in ("Prior","C SIMD")):
        raise ValueError("Different control in compiler comparison")
    for key,fn in c["Slop"]["maps"].items():
        layout = "Transpose" if key.endswith("32") else "Gather"
        if fn!=a[layout]["maps"][key]:
            raise ValueError("Selected layout differs from shipping code")
    for name,suffix in (("Prior",""),("Slop","-simd")):
        module = sdk["points-batch"+suffix+".wasm"]
        if any(c[name][k]!=module[k] for k in ("bytes","sha256")):
            raise ValueError("Release does not match study")


def check_run(data,study,modules,versions):
    names,copies,_,passes,_ = b.STUDIES[study]
    check_samples(data,modules,versions,names,copies,passes,b.ROWS,b.KEYS,b.r.ENGINES,b.sources(),HASHES)


def check_samples(data,modules,versions,names,copies,passes,rows,keys,engines,sources,hashes,
                  unscored=(),peer_base=131072,extra_fields=0):
    n = len(names)
    specs = {k:dict(bytes=v["bytes"],sha256=v["sha256"],
                    base=peer_base if copies.get(k,k) in b.PEERS else 0,
                    exports={key:m["export"] for key,m in v["maps"].items()}) for k,v in modules.items()}
    if (data["sources"]!=sources or data["modules"]!=specs or data["rows"]!=rows
            or data["passes"]!=passes or tuple(data["engines"])!=b.r.SIDES or len(data["affinity"])!=1
            or data["orders"]!={s:b.r.orders(names,i) for i,s in enumerate(b.r.SIDES)}):
        raise ValueError("Changed coordinate protocol")
    host = data["conditions"]
    if (host["samples"]<2 or host["acceptance"]!="NOT_RUN" or not isinstance(host["risks"],list)
            or not isinstance(host["gaps"],list)):
        raise ValueError("Missing run conditions")
    for i,side in enumerate(b.r.SIDES):
        step = -1 if i else 1
        results = data["engines"][side]
        if tuple(results)!=engines[::step]:
            raise ValueError("Changed engine order")
        for engine,trial in results.items():
            if not trial["version"] or versions.setdefault(engine,trial["version"])!=trial["version"]:
                raise ValueError("Different runtime")
            if tuple(trial["creation"])!=names[::step] or tuple(trial["results"])!=tuple(keys)[::step]:
                raise ValueError("Wrong creation or measurement order")
            for key,row in trial["results"].items():
                size = rows*(keys[key]+extra_fields)*(int(key[-2:])//8)+16
                samples = row["samples"]
                if row["hash"]!=hashes[key] or row["checkedBytes"]!=size*n*(n+2) or tuple(samples)!=names[::step]:
                    raise ValueError("Incomplete coordinate checks")
                for name,group in samples.items():
                    if len(group)!=n or any(type(x) not in (float,int) or not isfinite(x) or x<0 or
                            (x==0 and name!="Reset" and key not in unscored) for x in group):
                        raise ValueError("Invalid sample")


def validate(root=ROOT,rebuilt=False):
    if (root/"SHA256SUMS").read_text()!=manifest(root):
        raise ValueError("Changed coordinate files")
    builds = {k:load_build(root,k,rebuilt) for k in b.STUDIES}
    check_paths(builds["layouts"],builds["compiled"],footprint.verify()[1])
    versions,trials = {},{}
    for study,(_,_,_,_,tags) in b.STUDIES.items():
        group = []
        for tag in tags:
            data = read(root/(tag+".json"))
            check_run(data,study,builds[study]["modules"],versions)
            if group and group[0]["engines"]==data["engines"]:
                raise ValueError("Duplicate session")
            group.append(data)
        trials[study] = group
    if (versions["node"]!=builds["compiled"]["versions"]["node"]
            or len({t["affinity"][0] for group in trials.values() for t in group})!=1):
        raise ValueError("Changed CPU or Node build")
    return builds,trials,versions


class Controls:
    COPIES = {**b.FINAL,"C++":"C"}


def comparisons(trials,keys=b.KEYS):
    for engine,label in LABELS.items():
        for key in keys:
            group = list(windows(trials["compiled"],engine,key))
            changes = [100*(m["Slop"]/m["Prior"]-1) for m in group]
            peer = [name for name in b.PEERS if any(m[name]==min(m[x] for x in b.PEERS) for m in group)]
            yield [label,key,*(old.verdict(group,n,Controls) for n in (["Prior"],b.PEERS)),
                   f"{min(changes):+.1f}% to {max(changes):+.1f}%",", ".join(peer)]


def render(root=ROOT,rebuilt=False):
    builds,trials,versions = validate(root,rebuilt)
    rows = list(comparisons(trials))
    summary = []
    for i,name in ((2,"be82bfe"),(3,"Fastest peer")):
        counts = Counter(row[i] for row in rows)
        summary.append([name,*(counts[k] for k in old.OUTCOMES)])
    parts = ["## Results",table(["Slop against","Leads","Ties","Uncertain","Losses"],summary),
             table(["Engine","Function","be82bfe","Peers","Time change vs be82bfe","Fastest peer at least once"],rows),
             "## Input layouts",
             "Geometric mean of median time divided by the previous compiler’s median. "
             "Each engine has four schedules with equal weight. Lower is faster."]
    ratios = []
    for key in b.KEYS:
        for name in b.PROBES:
            by_engine = [[m[name]/m["Prior"] for m in windows(trials["layouts"],e,key)] for e in LABELS]
            values = [geometric_mean(sum(by_engine,[])),*map(geometric_mean,by_engine)]
            ratios.append([key,name,*(f"{x:.4f}" for x in values)])
    parts.append(table(["Function","Layout","Combined",*LABELS.values()],ratios))
    parts.extend(["## Code size","Whole module bytes and optimized instruction bytes per map in Node. "
                  "Slop modules include scalar entry points."])
    sizes,conditions = [],[]
    for study,(names,copies,_,passes,tags) in b.STUDIES.items():
        for name,meta in builds[study]["modules"].items():
            if name in (*copies,"Reset") or study=="layouts" and name not in b.PROBES:
                continue
            sizes.append([name,meta["bytes"],*(v["instructions"] for v in meta["maps"].values())])
        for tag,trial in zip(tags,trials[study],strict=True):
            host = trial["conditions"]
            conditions.append([f"[{tag}](history/points/{tag}.json)",len(names),passes,trial["affinity"][0],
                               host["samples"],", ".join(host["risks"]) or "None recorded"])
    parts.extend([table(["Module","Wasm",*b.KEYS],sizes),"## Conditions",
                  ", ".join(LABELS[e]+" "+versions[e] for e in LABELS)+". "
                  "The files include monitoring gaps. No external acceptance test ran.",
                  table(["Run","Entries","Passes","CPU","Observations","Flags"],conditions),
                  "## Median milliseconds per sample","Twelve samples per entry and schedule. "
                  "Each sample includes 128 resets and calls. Reset measures copying alone."])
    for tag,trial in zip(("First","Second"),trials["compiled"],strict=True):
        for side in b.r.SIDES:
            parts.append("### "+tag+" run, "+side+" order")
            for names in (("Slop","Prior",*b.PEERS),("Slop",*b.FINAL,"Reset")):
                result = []
                for e,label in LABELS.items():
                    for key in b.KEYS:
                        samples = trial["engines"][side][e]["results"][key]["samples"]
                        result.append([label,key,*(f"{median(samples[n]):.3f}" for n in names)])
                parts.append(table(["Engine","Function",*names],result))
    return "\n\n".join(parts)


def published():
    parts = (SRC/"points.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed point results")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",type=Path,default=ROOT)
    parser.add_argument("--archive",action="store_true")
    parser.add_argument("--rebuilt",action="store_true")
    args = parser.parse_args()
    if args.archive:
        archive(args.input)
    print(render(args.input,args.rebuilt))
