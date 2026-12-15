"""Replay copy costs and repeated calls with separate output on identical rows."""
import argparse
import gzip
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from statistics import median

import preserve_build as b
from preserve_build import cost
import wide_report as prior
from filter_report import LABELS,windows
from pair_report import read,check_listings
from scan_report import table
import point_report as q

HERE = b.SRC/"history/refill"
MARK = "<!-- refill results -->\n\n"
TAGS = {**cost.TAGS,"separate":b.TAGS}
KEY = "len5f32"
HASHES = {KEY:prior.DIGESTS["compiled"][0]}
FILES = ("builds.json","code.json.gz",*(tag+".json" for pair in TAGS.values() for tag in pair))


class Controls:
    COPIES = {**b.COPIES,"C++":"C"}


def rebuilt_data():
    # Only Zig uses the process-local vector mask in the new loop.
    return q.normalize(read(b.FOLDER/"builds.json"),read(b.FOLDER/"code.json"),("Zig",))


def manifest(folder):
    return "".join(f"{sha256((folder/name).read_bytes()).hexdigest()}  {name}\n" for name in FILES)


def archive(folder):
    folder.mkdir(parents=True)
    meta,code = rebuilt_data()
    (folder/"builds.json").write_text(json.dumps(meta,indent=2)+"\n")
    (folder/"code.json.gz").write_bytes(gzip.compress(json.dumps(code,separators=(",",":")).encode(),mtime=0))
    for tags in TAGS.values():
        for tag in tags:
            (folder/(tag+".json")).write_bytes((cost.ROOT/tag/"runs.json").read_bytes())
    (folder/"SHA256SUMS").write_text(manifest(folder))


def check_build(meta,code,old):
    modules = meta["modules"]
    if (meta["machine"]!="x86_64" or meta["versions"]!=old["versions"] or meta["sources"]!=b.sources()
            or set(meta["generated"])!=set(old["generated"]) or tuple(modules)!=b.NAMES
            or meta["generated"]["wide.kn"]!=old["generated"]["wide.kn"]):
        raise ValueError("Different inputs or toolchains")
    if (modules["Full"]!=old["modules"]["Slop"] or modules["Prefix"]!=modules["Full"]
            or any(modules[k]!=modules[v] for k,v in Controls.COPIES.items())
            or len({m["sha256"] for m in modules.values()})!=len(modules)-len(Controls.COPIES)-1):
        raise ValueError("Changed compact map or duplicate")
    for name,m in modules.items():
        original = b.COPIES.get(name,name)
        vectors = int(original not in ("C","C++","Rust"))
        if tuple(m["maps"])!=tuple(b.wide.KEYS):
            raise ValueError("Missing map")
        for k,fn in m["maps"].items():
            expected = "map-out."+k if original=="Slop" else old["modules"][original if original in b.wide.PEERS else "Slop"]["maps"][k]["export"]
            if fn["export"]!=expected or fn["vectors"]!=vectors:
                raise ValueError("Changed export or vector stores")
    check_listings(modules,code)


def check_run(study,data,meta,versions):
    separate = study=="separate"
    names,copies,_,rows,_,_,_,engines = b.wide.STUDIES["compiled"]
    if separate:
        names,copies,sources = b.NAMES,b.COPIES,b.sources()
    else:
        engines,sources = cost.ENGINES[study],cost.sources(study)
    q.check_samples(data,meta["modules"],versions,names,copies,cost.repeat.PASSES,rows,
                    cost.repeat.KEYS,engines,sources,HASHES,extra_fields=int(separate))
    for side in data["engines"].values():
        for run in side.values():
            row = run["results"][KEY]
            if study!="split":
                if "copies" in row:
                    raise ValueError("Unexpected phase timing")
                continue
            samples,copies = row["samples"],row["copies"]
            if tuple(copies)!=tuple(samples):
                raise ValueError("Missing copy series")
            for name,group in samples.items():
                for total,copy in zip(group,copies[name],strict=True):
                    if (type(copy) not in (int,float) or not isfinite(copy) or copy<0 or copy>total
                            or (name!="Reset" and (copy==0 or copy==total))):
                        raise ValueError("Invalid copy cost")


def validate(folder=HERE,rebuilt=False):
    if (folder/"SHA256SUMS").read_text()!=manifest(folder):
        raise ValueError("Changed refill evidence")
    old,_,versions = prior.validate()
    old = old["compiled"]
    meta = read(folder/"builds.json")
    code = json.loads(gzip.decompress((folder/"code.json.gz").read_bytes()))
    check_build(meta,code,old)
    if rebuilt and (meta,code)!=rebuilt_data():
        raise ValueError("Rebuilt inputs, binaries or listings differ")
    groups = {}
    for study,tags in TAGS.items():
        groups[study] = trials = [read(folder/(tag+".json")) for tag in tags]
        for run in trials:
            check_run(study,run,meta if study=="separate" else old,versions)
        if trials[0]["engines"]==trials[1]["engines"]:
            raise ValueError("Duplicate trial")
    if len({t["affinity"][0] for trials in groups.values() for t in trials})!=1:
        raise ValueError("CPU changed")
    return groups,meta,versions


def span(values):
    return f"{min(values):.3f} to {max(values):.3f}"


def changes(group,name):
    values = [100*(m["Slop"]/m[name]-1) for m in group]
    return f"{min(values):+.1f}% to {max(values):+.1f}%"


def phases(trials):
    for engine in cost.ENGINES["split"]:
        for name in ("Slop",*b.wide.PEERS,"Reset"):
            totals,refills,calls = [],[],[]
            for run in trials:
                for side in run["engines"].values():
                    row = side[engine]["results"][KEY]
                    times = row["samples"][name]
                    copies = row["copies"][name]
                    totals.append(median(times))
                    refills.append(median(copies))
                    calls.append(median(t-c for t,c in zip(times,copies,strict=True)))
            yield [LABELS[engine],name,span(totals),span(refills),span(calls)]


def render(folder=HERE,rebuilt=False):
    groups,meta,versions = validate(folder,rebuilt)
    scores = []
    for engine,label in LABELS.items():
        ms = list(windows(groups["separate"],engine,KEY))
        peers = b.wide.PEERS
        winners = [n for n in peers if any(m[n]==min(m[p] for p in peers) for m in ms)]
        verdicts = [q.old.verdict(ms,n,Controls) for n in (["Full"],["Prefix"],peers)]
        scores.append([label,*verdicts,changes(ms,"Full"),changes(ms,"Prefix"),", ".join(winners)])
    parts = ["## Separate output",table(["Engine","Full","Prefix","Peers","Time vs Full","Time vs Prefix",
                                       "Fastest peer at least once"],scores),
             "## Time spent restoring input",
             "Ranges of schedule medians in milliseconds. The last column subtracts the measured copy "
             "intervals within each sample before computing the median. Reset runs an empty callback.",
             table(["Engine","Build","Total","Copy","Remainder"],list(phases(groups["split"])))]
    compact = []
    for engine,label in LABELS.items():
        ms = list(windows(groups["prefix"],engine,KEY))
        compact.append([label,q.old.verdict(ms,b.wide.PEERS,q.Controls),
                        *(span([m[n] for m in ms]) for n in ("Slop","AssemblyScript","C SIMD","Reset"))])
    parts.extend(["## Restoring the output prefix in every compact module",
                  "Ranges of schedule medians in milliseconds, using the original modules.",
                  table(["Engine","Slop vs fastest peer","Slop","AssemblyScript","C SIMD","Reset"],compact)])
    rows = []
    for name,module in meta["modules"].items():
        if name in (*b.COPIES,"Prefix"):
            continue
        fn = module["maps"][KEY]
        rows.append([name,module["bytes"],fn["vectors"],fn["instructions"]])
    parts.extend(["## Generated code",
                  "Wasm includes eight functions and their batch entries. The last two columns cover len5f32 only.",
                  table(["Build","Wasm bytes","Vector stores in Wasm","Node optimized bytes"],rows)])
    flags = []
    for study,tags in TAGS.items():
        for tag,run in zip(tags,groups[study],strict=True):
            host = run["conditions"]
            flags.append([f"[{tag}](history/refill/{tag}.json)",run["affinity"][0],host["samples"],
                          ", ".join(host["risks"]) or "None recorded"])
    parts.extend(["## Conditions",", ".join(LABELS[e]+" "+versions[e] for e in LABELS)+". "
                  "The JSON records monitoring gaps. No external acceptance test ran.",
                  table(["Run","CPU","Observations","Flags"],flags)])
    for study,title in (("separate","Separate output"),("prefix","Prefix refill"),("split","Full refill with copy timing")):
        trials = groups[study]
        parts.append("## "+title+" medians in milliseconds")
        names = list(trials[0]["modules"])
        for section in (names[:7],names[7:]):
            rows = []
            for tag,run in zip(TAGS[study],trials,strict=True):
                for side,engines in run["engines"].items():
                    for engine,item in engines.items():
                        values = item["results"][KEY]["samples"]
                        rows.append([tag,side,LABELS[engine],*(f"{median(values[n]):.3f}" for n in section)])
            parts.append(table(["Run","Order","Engine",*section],rows))
    return "\n\n".join(parts)


def published():
    parts = (b.SRC/"refill.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed comparison tables")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=HERE)
    cli.add_argument("--archive",action="store_true")
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        archive(args.input)
    print(render(args.input,args.rebuilt))
