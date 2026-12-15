"""Rebuild the byte shuffle comparisons, including both exploratory matrices."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import geometric_mean, median

from build import SRC
import byte_build as base
import byte_report as old
from filter_report import LABELS, windows
import footprint
import shuffle_build as b
import shuffle_probes as p
import shuffle_segments as s
from scan_report import table

ROOT = SRC/"history/byte-shuffles"
MARK = "<!-- shuffle results -->\n\n"
STUDIES = ((p,("probe","again")),(s,("split","more")),(b,("first","second")))
SELECTED = "Segments swizzle"


def entries():
    for study,tags in STUDIES:
        for file in ("builds.json","code.json"):
            yield study.COMPILED.name+"-"+file,study.COMPILED/file
        for tag in tags:
            yield tag+".json",p.HERE/tag/"runs.json"


def manifest(root):
    return "".join(f"{sha256((root/name).read_bytes()).hexdigest()}  {name}\n" for name,_ in entries())


def archive(root):
    root.mkdir(parents=True)
    for name,source in entries():
        (root/name).write_bytes(source.read_bytes())
    (root/"SHA256SUMS").write_text(manifest(root))


def read_build(root,study,rebuilt):
    files = ("builds.json","code.json")
    paths = [root/(study.COMPILED.name+"-"+f) for f in files]
    if rebuilt and any(a.read_bytes()!=(study.COMPILED/f).read_bytes()
                       for a,f in zip(paths,files,strict=True)):
        raise ValueError("Build or listing did not reproduce")
    meta,code = map(old.prior.read,paths)
    mods = meta["modules"]
    if (meta["baseline"]!=p.BASE or meta["sources"]!=study.sources() or meta["machine"]!="x86_64"
            or tuple(mods)!=study.NAMES):
        raise ValueError("Unexpected shuffle inputs")
    for copy,original in {**study.COPIES,"Reset":"Slop"}.items():
        if mods[copy]!=mods[original]:
            raise ValueError("Different control binaries")
    if len({m["sha256"] for m in mods.values()})!=len(study.NAMES)-len(study.COPIES)-1:
        raise ValueError("Unexpected duplicate binary")
    keys = base.KEYS if study is b else p.KEYS
    for m in mods.values():
        if tuple(m["maps"])!=tuple(keys):
            raise ValueError("Wrong map set")
    old.prior.check_listings(mods,code)
    return meta


def check_paths(builds,previous,sdk):
    if any(trial["versions"]!=previous["versions"] for trial in builds.values()):
        raise ValueError("Changed peer compilers")
    baseline = previous["modules"]
    first,second,final = [builds[study]["modules"] for study,_ in STUDIES]
    for name in ("Slop","C SIMD"):
        target = baseline[name]
        reduced = {**target,"maps":{k:target["maps"][k] for k in p.KEYS}}
        if first[name]!=reduced or second[name]!=reduced:
            raise ValueError("Changed starting module")
    for name in set(p.TYPES)&set(s.TYPES):
        if first[name]!=second[name]:
            raise ValueError("Different repeated candidate")
    if final["Prior"]!=baseline["Slop"] or any(final[n]!=baseline[n] for n in ("Scalar",*base.fb.PEERS)):
        raise ValueError("Changed original comparison")
    current = final["Slop"]
    if any(current[k]!=sdk[k] for k in ("bytes","sha256")):
        raise ValueError("Study module differs from packaged library")
    for key,m in current["maps"].items():
        before = baseline["Slop"]["maps"][key]
        if key in p.KEYS:
            if m!=second[SELECTED]["maps"][key] or m["listing"]==before["listing"]:
                raise ValueError("Compiler did not emit selected candidate")
        elif m!=before:
            raise ValueError("Unrelated Slop filter changed")
    for name in b.REMIX:
        for key,m in final[name]["maps"].items():
            before = baseline["C SIMD"]["maps"][key]
            if (m==before)==(key in p.KEYS):
                raise ValueError("C rewrite changed the wrong functions")


def validate(root=ROOT,rebuilt=False):
    if (root/"SHA256SUMS").read_text()!=manifest(root):
        raise ValueError("Changed shuffle archive")
    builds = {study:read_build(root,study,rebuilt) for study,_ in STUDIES}
    previous,_ = old.prior.read_archive(p.PREVIOUS,old.FILES,p.COMPILED,False)
    check_paths(builds,previous,footprint.verify()[1]["filters-batch-u8-simd.wasm"])
    trials,versions = {},{}
    for study,tags in STUDIES:
        group = []
        for tag in tags:
            data = old.prior.read(root/(tag+".json"))
            old.check_run(data,builds[study]["modules"],versions,study)
            if group and data["engines"]==group[0]["engines"]:
                raise ValueError("Repeated identical data")
            group.append(data)
        trials[study] = group
    if (len({run["affinity"][0] for group in trials.values() for run in group})!=1
            or versions["node"]!=previous["versions"]["node"]):
        raise ValueError("Changed CPU or runtime")
    return builds,trials,versions


def candidate_rows(trials,study):
    for name in study.TYPES:
        by_engine = [[m[name]/m["Slop"] for key in p.KEYS for m in windows(trials[study],engine,key)]
                     for engine in LABELS]
        yield [name,geometric_mean(sum(by_engine,[])),*map(geometric_mean,by_engine)]


def comparisons(trials):
    for engine,label in LABELS.items():
        for key in b.KEYS:
            group = list(windows(trials[b],engine,key))
            peer = [n for n in b.PEERS if any(m[n]==min(m[x] for x in b.PEERS) for m in group)]
            changes = [100*(m["Slop"]/m["Prior"]-1) for m in group]
            yield [label,key,*(old.verdict(group,n,b) for n in (["Prior"],base.fb.PEERS,b.PEERS)),
                   f"{min(changes):+.1f}% to {max(changes):+.1f}%",", ".join(peer)]


def results(trials):
    rows = list(comparisons(trials))
    totals = []
    for i,name in ((2,"0ff9a8c"),(3,"Original peers"),(4,"Expanded peers")):
        count = Counter(row[i] for row in rows)
        totals.append([name,*(count[k] for k in old.OUTCOMES)])
    return ["## Results for the three changed maps",
            table(["Slop against","Leads","Ties","Uncertain","Losses"],totals),
            table(["Engine","Filter","0ff9a8c","Original","Expanded","Time change vs 0ff9a8c",
                   "Fastest at least once"],rows)]


def published():
    parts = (SRC/"byte-shuffles.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Shuffle results changed")


def render(root=ROOT,rebuilt=False):
    builds,trials,versions = validate(root,rebuilt)
    modules = builds[b]["modules"]
    parts = results(trials)
    parts.extend(["## Exploratory layouts",
                  "Geometric mean of the time ratio to 0ff9a8c within each schedule. "
                  "A value below one means less time. The combined column gives equal weight to "
                  "each of the 48 engine, filter and schedule combinations."])
    for study,title in ((p,"First search"),(s,"Second search")):
        choices = list(candidate_rows(trials,study))
        if study is s and min(choices,key=lambda r:r[1])[0]!=SELECTED and root==ROOT:
            raise ValueError("Different observed minimum")
        parts.extend(["### "+title,
                      table(["Layout","Combined",*LABELS.values()],
                            [[name,*(f"{v:.4f}" for v in values)] for name,*values in choices])])
    parts.extend(["## Module and instruction sizes",
                  "The Wasm column gives whole module bytes. The other columns measure optimized "
                  "instruction bytes per map in Node, including tails and checks. "
                  "The Slop library includes scalar entry points.",
                  table(["Build","Wasm",*b.KEYS],
                        [[name,entry["bytes"],*(entry["maps"][k]["instructions"] for k in b.KEYS)]
                         for name,entry in modules.items() if name not in (*b.COPIES,"Reset")])])
    flags = []
    for study,tags in STUDIES:
        for tag,trial in zip(tags,trials[study],strict=True):
            host = trial["conditions"]
            flags.append([f"[{tag}](history/byte-shuffles/{tag}.json)",len(study.NAMES),
                          trial["passes"],trial["affinity"][0],host["samples"],
                          ", ".join(host["risks"]) or "None recorded"])
    parts.extend(["## Run conditions",
                  ", ".join(LABELS[e]+" "+versions[e] for e in LABELS)+". "
                  "Each file includes monitoring gaps. No external acceptance test ran.",
                  table(["Run","Entries","Passes","CPU","Observations","Flags"],flags),
                  "## Median milliseconds in the compiler comparison",
                  "Each cell covers 20 samples of 128 passes. A pass includes a reset. "
                  "Reset alone measures copying the input. All entries ran in the same rounds."])
    for tag,trial in zip(("first","second"),trials[b],strict=True):
        for side in old.r.SIDES:
            groups = [(label,key,trial["engines"][side][e]["results"][key]["samples"])
                      for e,label in LABELS.items() for key in b.KEYS]
            parts.append(f"### {tag.title()} run, {side} order")
            for names in (("Slop","Prior","Scalar",*base.fb.PEERS),
                          ("Slop",*b.REMIX,"Reset"),tuple(b.COPIES)):
                parts.append(table(["Engine","Filter",*names],[
                    [name,k,*(f"{median(ms[n]):.3f}" for n in names)] for name,k,ms in groups]))
    return "\n\n".join(parts)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true",help="collect the six named runs into a new directory")
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        archive(args.input)
    print(render(args.input,args.rebuilt))
