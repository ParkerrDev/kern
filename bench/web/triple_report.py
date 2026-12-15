"""Check the word triple experiments and render the recorded comparisons."""
import argparse
from pathlib import Path
from statistics import geometric_mean

from build import SRC
from counter_memory import identity
from filter_report import LABELS, windows
import pair_report as prior
import pair_runs as r
from scan_report import table
import triple_build as build
import triple_probes as probes

ROOT = SRC/"history/word-triples"
TRIALS = {**dict.fromkeys(probes.TRIALS,probes.NAMES),**build.TESTS}
FILES = ("builds.json","code.json",*(s+".json" for s in TRIALS))
MARK = "<!-- word-triples results -->\n\n"
EXPANDED = (*r.fb.PEERS,*build.EXTRA)


def check_build(meta,code):
    old = prior.read(prior.ROOT/"builds.json")
    modules = meta["modules"]
    if (meta["sources"]!=build.sources() or meta["previous"]!=probes.BASE or meta["versions"]!=old["versions"]
            or meta["machine"]!=old["machine"] or tuple(modules)!=(*build.ALL[:-2],"Split","Transpose")):
        raise ValueError("Changed build or sources")
    for name in ("Original",*r.fb.PEERS):
        if modules[name]!=old["modules"]["Slop" if name=="Original" else name]:
            raise ValueError("Reference module or machine code changed")
    archive = ROOT.parent/probes.BASE[:7]
    base = prior.read(archive/"footprint.json")["current"]["modules"]
    released = ROOT.parent/"c4d505b"
    sdk = prior.read(released/"footprint.json")["current"]
    if sdk["sha256"]!="83e1572d04de2536bbee971cef251e24e96140e011114b8b1a8e7a2816cfc459":
        raise ValueError("Changed c4d505b SDK")
    prior.check_sdk_change(modules,base,sdk["modules"],archive,released)
    for key in r.fb.ARITY:
        changed = modules["Slop"]["maps"][key]!=modules["Original"]["maps"][key]
        if changed!=(key in probes.KEYS):
            raise ValueError("Unexpected change to filter")
    for name,mod in modules.items():
        narrow = name in (*build.EXTRA,"Split","Transpose")
        if tuple(mod["maps"])!=tuple(probes.KEYS if narrow else r.fb.ARITY):
            raise ValueError("Unexpected map set")
        if narrow or name=="Slop":
            if any(row["vectors"]!=1 for row in mod["maps"].values()):
                raise ValueError("Expected packed store")
    prior.check_listings(modules,code)


def check_run(tag,data,modules,versions,files=None):
    names = TRIALS[tag]
    probe = tag in probes.TRIALS
    keys = tuple(r.fb.ARITY if names==build.FULL else probes.KEYS)
    prior.check_schedule(data,versions,names,keys,probes.sources() if probe else build.sources())
    if tuple(data["modules"])!=names:
        raise ValueError("Missing implementation")
    for name,record in data["modules"].items():
        ref = name
        if name in ("Copy","Reset"):
            ref = "Original" if probe else "Slop"
        expected = prior.spec(modules["Slop" if ref=="Overlap" else ref])
        if probe:
            expected.update(base=0,exports={k:"map."+k for k in keys})
            if files and expected!={**identity(files[name]["wasm"]), "base":0,"exports":files[name]["exports"]}:
                raise ValueError("Rebuilt probe changed")
        if record!=expected:
            raise ValueError("Measurement does not match the build")


def validate(root=ROOT,rebuilt=False):
    meta,code = prior.read_archive(root,FILES,probes.HERE/"compiled",rebuilt)
    check_build(meta,code)
    files = probes.variants() if rebuilt else None
    trials = {tag:prior.read(root/(tag+".json")) for tag in TRIALS}
    versions = {}
    for tag,data in trials.items():
        check_run(tag,data,meta["modules"],versions,files)
    if len({v["affinity"][0] for v in trials.values()})!=1:
        raise ValueError("Different CPUs")
    for a,b in (probes.TRIALS,("first","second"),("matched","repeat")):
        if trials[a]["engines"]==trials[b]["engines"]:
            raise ValueError("Duplicated run")
    return meta,code,trials,versions


def comparisons(trials):
    for key in probes.KEYS:
        for engine,label in LABELS.items():
            full = list(prior.groups(trials,engine,key,False))
            matched = list(prior.groups(trials,engine,key,True))
            yield [key,label,prior.verdict(full,["Original"]),prior.verdict(full,r.fb.PEERS),
                   prior.verdict(matched,EXPANDED),*[f'{100*(m["Slop"]/m["Original"]-1):+.1f}%' for m in full]]


def summary(trials):
    for engine,label in LABELS.items():
        rows = [m for key in probes.KEYS for m in prior.groups(trials,engine,key,False)]
        columns = []
        for key in ("Slop","Copy","Reset"):
            ratio = geometric_mean(m[key]/m["Original"] for m in rows)
            columns.append(f"{100*(ratio-1):+.1f}%")
        yield [label,*columns]


def probe_results(trials):
    for engine,label in LABELS.items():
        rows = [m for key in probes.KEYS for m in windows([trials[t] for t in probes.TRIALS],engine,key)]
        for name in ("Transpose","Overlap","Split","Copy"):
            ratios = [m[name]/m["Original"] for m in rows]
            yield [label,name,f"{100*(geometric_mean(ratios)-1):+.1f}%",sum(x<1 for x in ratios),
                   ratios.count(1),sum(x>1 for x in ratios)]


def machine(meta,code):
    for name,mod in meta["modules"].items():
        if name=="C++":
            continue
        fn = mod["maps"]["middle"]
        ops = [line.split()[1] for line in code[fn["listing"]]]
        yield [name,mod["bytes"],fn["instructions"],*[ops.count(op) for op in ("vpinsrd","vshufps","vpshufb")]]


def measurements(trials,tag,key):
    names = TRIALS[tag]
    rows = []
    for engine,label in LABELS.items():
        for side,row in zip(r.SIDES,windows([trials[tag]],engine,key),strict=True):
            rows.append([label,side,*[round(row[n],4) for n in names]])
    return table(["Engine","Order",*names],rows)


def render(root=ROOT,rebuilt=False):
    meta,code,trials,versions = validate(root,rebuilt)
    parts = ["## Four revised filters",
             "The first two results per row use the full runs. The third includes both extra C programs in "
             "the expanded runs. A lead or loss requires the same direction in all four schedules, with "
             "each gap larger than the greater absolute difference between the identical binaries "
             "(Slop and Copy, C and C++). A tie requires equality in all four. Other outcomes are uncertain. "
             "This rule describes the sample and gives no confidence interval.",
             "Percentages give the change in time from b6633f2 in each full run, forward (F) and reverse (R). "
             "Negative numbers mean less time.",
             table(["Filter","Engine","vs b6633f2","vs original peers","vs expanded peers","1 F","1 R","2 F","2 R"],
                   comparisons(trials)),
             "Each change below uses the geometric mean of 16 time ratios to b6633f2 across the four "
             "revised filters in the full runs. Copy runs the same bytes as Slop. Reset only copies the inputs.",
             table(["Engine","Slop","Copy","Reset"],summary(trials)),
             "## All eight filters",
             "Each cell shows the comparison with b6633f2 followed by the comparison with the fastest "
             "original peer in each schedule. Four unchanged maps provide a check on variation.",
             table(["Filter",*LABELS.values()],prior.full_results(trials)),
             "## Probe selection",
             "Each row uses 16 median time ratios to Original across four filters, two runs and both orders. "
             "The change is the geometric mean of those ratios minus one. Counts compare individual medians "
             "directly, without applying the rule for the compiled comparisons. Copy duplicates Original.",
             table(["Engine","Probe","Change","Lower","Equal","Higher"],probe_results(trials)),
             "## Optimized Node code",
             "The last four columns cover the whole optimized middle function, including unrolled copies and "
             "tails. They exclude separate callees. C and C++ were identical. The extra C programs export four "
             "functions. Other module sizes include all eight filters.",
             table(["Build","Wasm bytes","Code bytes","vpinsrd","vshufps","vpshufb"],machine(meta,code)),
             "## Medians in milliseconds",
             "Each cell covers 32 copies and calls over 131,075 rows. Reset only copies. Original is b6633f2. "
             "Copy duplicates Original for probes and Slop in the compiled runs. The driver checks the result "
             "and the complete suffix after each block."]
    for tag,title in (("first","Full run 1"),("second","Full run 2"),("matched","Expanded peers 1"),
                      ("repeat","Expanded peers 2"),("probes","Probes 1"),("again","Probes 2")):
        parts.append("<details><summary>"+title+"</summary>")
        for key in probes.KEYS:
            parts += ["### "+key, measurements(trials,tag,key)]
        parts.append("</details>")
    rows = []
    for tag,trial in trials.items():
        host = trial["conditions"]
        rows.append([f"[{tag}](history/word-triples/{tag}.json)",len(TRIALS[tag]),trial["affinity"][0],
                     host["samples"],", ".join(host["risks"]) or "None recorded"])
    parts += ["## Run conditions",
              ", ".join(LABELS[e]+" "+versions[e] for e in r.ENGINES)+". "
              "Observation files record monitoring gaps. No external acceptance test ran.",
              table(["Raw data","Entries per round","CPU","Samples","Flags"],rows)]
    return "\n\n".join(parts)


def published():
    parts = (SRC/"word-triples.md").read_text().split(MARK)
    if len(parts)!=2 or render()+"\n"!=parts[1]:
        raise ValueError("Word triple tables changed")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=ROOT)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
