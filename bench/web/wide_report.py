"""Replay the wide-coordinate studies and match all emitted Slop maps."""
import argparse
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
from statistics import geometric_mean,median

import point_report as q
from build import SRC
from filter_report import LABELS,windows
from pair_report import check_listings,read
from scan_report import table
import wide_build as b
import wide_repeat as repeat
import wide_chromium as eager
import wide_offset as offset

EXTRA = {"repeat":repeat,"eager":eager,"offset":offset}

ROOT = SRC/"history/wide"
MARK = "<!-- wide results -->\n\n"
DIGESTS = {
    "layouts":[
        1437375428, 505581199, 4129529231, 3639290912, 1701127472, 2002365606, 2611570836,
        3211696870, 3572815323, 3524937567, 1847273173, 532576556, 2718591687, 328742104,
        4208940452, 3276033602, 2309613440, 3515522853, 1941022404, 1884641709, 3379266467,
        1909203786, 1866731552, 425736182, 777547866, 3179641354, 692127994, 416333630,
        3235201432, 436360913, 333594146, 706643548, 4135594720, 3925895960, 2793468885,
        313428134, 773274772, 4263408991, 2239568202, 1767759029, 828364922, 1218585714,
        1880524458, 1192807900, 1961972050, 3652634658, 1337883654, 3800658494, 618815779,
        3792901104, 2294969104, 2726698188, 2095972597, 2034748081, 3288715744, 276533434],
    "compiled":[2884000247,2960464575,2315021338,877722417,2695507238,2132115543,2927671348,2927200405],
}


def files():
    for study,spec in b.STUDIES.items():
        yield study+"-builds.json"
        yield study+"-code.json.gz"
        for tag in spec[5]:
            yield tag+".json"
    for protocol in EXTRA.values():
        for tag in protocol.TAGS:
            yield tag+".json"


def manifest(root):
    return "".join(f"{sha256((root/f).read_bytes()).hexdigest()}  {f}\n" for f in files())


def rebuilt_data(study):
    folder = b.HERE/study
    return q.normalize(read(folder/"builds.json"),read(folder/"code.json"))


def archive(root):
    root.mkdir(parents=True)
    for study,spec in b.STUDIES.items():
        build,code = rebuilt_data(study)
        (root/(study+"-builds.json")).write_text(json.dumps(build,indent=2)+"\n")
        raw = json.dumps(code,separators=(",",":")).encode()
        (root/(study+"-code.json.gz")).write_bytes(gzip.compress(raw,mtime=0))
        for tag in spec[5]:
            (root/(tag+".json")).write_bytes((b.HERE/tag/"runs.json").read_bytes())
    for protocol in EXTRA.values():
        for tag in protocol.TAGS:
            (root/(tag+".json")).write_bytes((b.HERE/tag/"runs.json").read_bytes())
    (root/"SHA256SUMS").write_text(manifest(root))


def load_build(root,study,rebuilt):
    meta = read(root/(study+"-builds.json"))
    code = json.loads(gzip.decompress((root/(study+"-code.json.gz")).read_bytes()))
    if rebuilt and (meta,code)!=rebuilt_data(study):
        raise ValueError("Different wide build or listing")
    names,copies,reset,_,_,_,keys,_ = b.STUDIES[study]
    modules = meta["modules"]
    generated = {"wide.kn"}
    controls = {**copies,"Reset":reset}
    if study=="compiled":
        generated.update(("points.rs","points.c","explicit.c","explicit.zig","explicit.ts"))
        controls["C++"] = "C"
    if (meta["baseline"]!=b.BASE or meta["sources"]!=b.sources() or meta["machine"]!="x86_64"
            or tuple(modules)!=names or set(meta["generated"])!=generated):
        raise ValueError("Changed study inputs")
    if (any(modules[k]!=modules[v] for k,v in controls.items())
            or len({x["sha256"] for x in modules.values()})!=len(names)-len(controls)):
        raise ValueError("Unexpected duplicate or changed control")
    for module in modules.values():
        if tuple(module["maps"])!=tuple(keys) or any(fn["vectors"]!=1 for fn in module["maps"].values()):
            raise ValueError("Incorrect wide SIMD maps")
    check_listings(modules,code)
    return meta


def check_compiler(layouts):
    # Rebuild all 56 maps in the original export order. Compare the complete
    # text and normalized optimized listing of each function with the probe.
    folder = b.HERE/"layouts"
    b.library(folder,b.ALL,"./slop","Latest")
    result = b.inspect(folder/"Latest.wasm",{k:"map."+k for k in b.ALL},{},1)
    if result["maps"]!=layouts["modules"]["Unpack"]["maps"]:
        raise ValueError("Compiler does not reproduce the selected layout")


def check_run(data,study,modules,versions):
    names,copies,_,rows,passes,_,keys,engines = b.STUDIES[study]
    hashes = dict(zip(keys,DIGESTS[study],strict=True))
    # All original len5f32 schedules are excluded, even ones without zeros.
    unscored = repeat.KEYS if study=="compiled" else ()
    q.check_samples(data,modules,versions,names,copies,passes,rows,keys,engines,b.sources(),hashes,unscored)


def check_repeat(data,modules,versions,protocol):
    names,copies,_,rows,_,_,keys,engines = b.STUDIES["compiled"]
    hashes = dict(zip(keys,DIGESTS["compiled"],strict=True))
    if protocol!=repeat:
        engines = ("chromium",)
    q.check_samples(data,modules,versions,names,copies,repeat.PASSES,rows,repeat.KEYS,engines,
                    protocol.sources(),hashes,peer_base=offset.BASE if protocol==offset else 131072)


def comparison_trials(trials):
    # Preserve every original observation. Select entire rows, never individual samples.
    selected = []
    for short,long in zip(trials["compiled"],trials["repeat"],strict=True):
        engines = {}
        for side,group in short["engines"].items():
            engines[side] = {name:dict(results={**trial["results"],**long["engines"][side][name]["results"]})
                             for name,trial in group.items()}
        selected.append(dict(engines=engines))
    return selected


def validate(root=ROOT,rebuilt=False):
    if manifest(root)!=(root/"SHA256SUMS").read_text():
        raise ValueError("Changed wide archive")
    builds = {k:load_build(root,k,rebuilt) for k in b.STUDIES}
    if builds["layouts"]["versions"]!=builds["compiled"]["versions"]:
        raise ValueError("Different tools")
    if rebuilt:
        check_compiler(builds["layouts"])
    trials,versions = {},{}
    for study,spec in b.STUDIES.items():
        group = []
        for tag in spec[5]:
            data = read(root/(tag+".json"))
            check_run(data,study,builds[study]["modules"],versions)
            if group and group[0]["engines"]==data["engines"]:
                raise ValueError("Duplicate trial")
            group.append(data)
        trials[study] = group
    for name,protocol in EXTRA.items():
        trials[name] = [read(root/(tag+".json")) for tag in protocol.TAGS]
        for data in trials[name]:
            check_repeat(data,builds["compiled"]["modules"],versions,protocol)
        if trials[name][0]["engines"]==trials[name][1]["engines"]:
            raise ValueError("Duplicate repeat")
    if (versions["node"]!=builds["compiled"]["versions"]["node"]
            or len({t["affinity"][0] for g in trials.values() for t in g})!=1):
        raise ValueError("Changed Node or CPU")
    return builds,trials,versions


def probe_rows(trials):
    for key in b.ALL:
        group = list(windows(trials["layouts"],"node",key))
        ratios = [geometric_mean(m[name]/m["Prior"] for m in group) for name in b.LAYOUTS]
        status = set()
        for m in group:
            gap = abs(m["Prior"]-m["Prior copy"])
            d = m["Prior"]-m["Unpack"]
            status.add("lead" if d>gap else "loss" if d < -gap else "uncertain" if d else "tie")
        yield key,ratios,status.pop() if len(status)==1 else "uncertain"


def chromium_tables(trials):
    names = b.STUDIES["compiled"][0]
    summaries,rows = [],[]
    for study,label in (("repeat","Default"),("eager","Eager"),("offset","Offset")):
        group = list(windows(trials[study],"chromium","len5f32"))
        verdicts = [q.old.verdict(group,peers,q.Controls) for peers in (["Prior"],b.PEERS)]
        summaries.append([label,*verdicts])
        for i,medians in enumerate(group):
            rows.append([EXTRA[study].TAGS[i//2],b.r.SIDES[i%2],*(f"{medians[k]:.3f}" for k in names)])
    return ["## Chromium len5f32 diagnostics",
            "Medians in milliseconds for 768 resets and calls. Only Default contributes to the comparison above.",
            table(["Setting","748a3dd","Fastest peer"],summaries),
            table(["Run","Order",*names],rows)]


def render(root=ROOT,rebuilt=False):
    builds,trials,versions = validate(root,rebuilt)
    chosen = comparison_trials(trials)
    rows = list(q.comparisons({"compiled":chosen},b.KEYS))
    summary = []
    for i,name in ((2,"748a3dd"),(3,"Fastest peer")):
        for bits in ("32","64"):
            c = Counter(row[i] for row in rows if row[1].endswith(bits))
            summary.append([name,"f"+bits,*(c[k] for k in q.old.OUTCOMES)])
    parts = ["## Compiler comparison",table(["Slop against","Type","Leads","Ties","Uncertain","Losses"],summary),
             table(["Engine","Function","748a3dd","Peers","Time change vs 748a3dd","Fastest peer at least once"],rows),
             *chromium_tables(trials),
             "## Node layout probes",
             "The entries are geometric means of median time divided by the corresponding median for 748a3dd. "
             "Each field count has four schedules with equal weight. Lower is faster."]
    probes = list(probe_rows(trials))
    for bits in ("32","64"):
        group = [(k,values,verdict) for k,values,verdict in probes if k.endswith(bits)]
        totals = [geometric_mean(v[i] for _,v,_ in group) for i in range(len(b.LAYOUTS))]
        scores = [[k,*(f"{x:.4f}" for x in values),verdict] for k,values,verdict in group]
        scores.append(["All f"+bits,*(f"{x:.4f}" for x in totals),""])
        parts.append(table(["Function",*b.LAYOUTS,"Unpack vs prior"],scores))
    parts.extend(["## Module and optimized code sizes",
                  "Wasm bytes include every export. The Node column sums optimized instruction bytes "
                  "for the batch maps only. Different studies use different export counts."])
    sizes,flags = [],[]
    for study,(names,copies,_,n,passes,tags,keys,engines) in b.STUDIES.items():
        for name,m in builds[study]["modules"].items():
            if name in (*copies,"Reset"):
                continue
            sizes.append([study,name,len(keys),m["bytes"],sum(fn["instructions"] for fn in m["maps"].values())])
        for tag,run in zip(tags,trials[study],strict=True):
            host = run["conditions"]
            flags.append([f"[{tag}](history/wide/{tag}.json)",len(engines),n,passes,run["affinity"][0],
                          host["samples"],", ".join(host["risks"]) or "None recorded"])
    for study,protocol in EXTRA.items():
        for tag,run in zip(protocol.TAGS,trials[study],strict=True):
            host = run["conditions"]
            count = len(run["engines"]["forward"])
            flags.append([f"[{tag}](history/wide/{tag}.json)",count,run["rows"],run["passes"],run["affinity"][0],
                          host["samples"],", ".join(host["risks"]) or "None recorded"])
    parts.extend([table(["Study","Build","Maps","Wasm","Node"],sizes),"## Run conditions",
                  ", ".join(LABELS[e]+" "+versions[e] for e in LABELS)+". Each file includes monitoring gaps. "
                  "No external acceptance test ran.",
                  table(["Run","Engines","Rows","Passes","CPU","Observations","Flags"],flags),
                  "## Median milliseconds in the compiler comparison",
                  "Each entry has twelve samples per schedule. Each sample includes 768 resets and calls for "
                  "len5f32 and 96 for the other functions. Reset times the copy alone."])
    for tag,trial in zip(("First","Second"),chosen,strict=True):
        for side in b.r.SIDES:
            parts.append("### "+tag+" run, "+side+" order")
            for names in (("Slop","Prior",*b.PEERS),("Slop",*b.COPIES,"Reset")):
                rows = []
                for e,label in LABELS.items():
                    for key in b.KEYS:
                        samples = trial["engines"][side][e]["results"][key]["samples"]
                        rows.append([label,key,*(f"{median(samples[n]):.3f}" for n in names)])
                parts.append(table(["Engine","Function",*names],rows))
    rejected = []
    names = b.STUDIES["compiled"][0]
    for tag,trial in zip(b.STUDIES["compiled"][5],trials["compiled"],strict=True):
        for side,group in trial["engines"].items():
            for engine,row in group.items():
                values = row["results"]["len5f32"]["samples"]
                zeros = [name+" ("+str(v.count(0))+")" for name,v in values.items() if name!="Reset" and 0 in v]
                rejected.append([tag,side,LABELS[engine],", ".join(zeros) or "None",
                                 *(f"{median(values[n]):.3f}" for n in names)])
    parts.extend(["## Excluded len5f32 timings at 96 passes",
                  "Medians in milliseconds. Zero counts exclude the copy-only timer.",
                  table(["Run","Order","Engine","Zero samples",*names],rejected)])
    return "\n\n".join(parts)


def published():
    parts = (SRC/"wide.md").read_text().split(MARK)
    if len(parts)!=2 or parts[1]!=render()+"\n":
        raise ValueError("Changed wide results")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--archive",action="store_true")
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.archive:
        archive(args.input)
    print(render(args.input,args.rebuilt))
