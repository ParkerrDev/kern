"""Check the pinned inline count study, including both orders and duplicate drivers."""
import argparse
from hashlib import sha256
from pathlib import Path
from statistics import geometric_mean,median

from build import SRC
import block_probes as probes
import block_tails as tails
import block_order as order
import block_runs as runs
import block_warmup as warmup
import block_diagnostics as diagnostic
import long_report as last
import scan_report as r
import span_report as tables
from scan_vector_report import stable

HISTORY = SRC/"history/inline-blocks"
TRIALS = {"probes":probes,"tails":tails,"order":order}
TESTS = ("compiled","repeat")
CASES = {**last.CASES,"edge":"112 to 143","midpoint":"192","cross":"240 to 271","byte":"0 to 255"}
SHORT = ("aligned","mixed",*runs.SHORT)
LONG = ("double",*runs.LONG)
GROUPS = {"Below 128":SHORT,"128 to 255 only":("block","middle","midpoint"),
          "Across a boundary":("edge","cross","byte"),"At least 256":LONG}


def validate(root=HISTORY,rebuilt=False):
    return validate_rows(root,rebuilt,runs,TRIALS)


def validate_rows(root,rebuilt,comparison,trials,groups=GROUPS,extra=()):
    probes = trials["probes"]
    samples,versions,variants = {},{},{}
    for tag,study in trials.items():
        data = samples[tag] = r.read(root/tag/"runs.json")
        r.check_run(data,versions,study.NAMES,getattr(study,"MODES",probes.MODES),study.sources,probes.ROUNDS,True)
        modules = data["modules"]
        if len({spec["driver"]["sha256"] for spec in modules.values()})!=len(modules)-1:
            raise ValueError("Duplicate probe")
        for name,spec in modules.items():
            if variants.setdefault(name,spec)!=spec:
                raise ValueError("Changed probe across studies")
        if rebuilt and modules!=study.variants()[1]:
            raise ValueError("Changed probes")
    build = r.read(root/"compiled/builds.json")
    comparison.study().controls(build)
    if build["modules"]["Prior"]!=variants["Prior"] or build["modules"]["Slop"]!=variants[comparison.SELECTED]:
        raise ValueError("Changed selection or baseline")
    if rebuilt and build!=r.read(comparison.HERE/"builds.json"):
        raise ValueError("Changed compiled driver or machine code")
    widths = [mode for modes in groups.values() for mode in modes]
    new = {"edge",*runs.EXTRA,*extra}
    if (sorted(widths)!=sorted(comparison.MODES) or set(comparison.MODES)-last.runs.MODES.keys()!=new
            or any(comparison.MODES[m]!=v for m,v in last.runs.MODES.items())):
        raise ValueError("Missing or changed prior workloads")
    if [next(iter(comparison.MODES)),next(reversed(comparison.MODES))]!=["block","double"]:
        raise ValueError("Wrong first workload")
    for tag in TESTS:
        data = samples[tag] = r.read(root/tag/"runs.json")
        r.check_run(data,versions,comparison.NAMES,comparison.MODES,comparison.sources,comparison.ROUNDS,False)
        r.builds(tag,build,data,versions,probes.BASE,comparison.NAMES)
    for side in r.p.SIDES:
        for engine in r.p.ENGINES:
            if samples["compiled"]["engines"][side][engine]==samples["repeat"]["engines"][side][engine]:
                raise ValueError("Duplicate run")
    return samples,build,versions


def agreement(samples):
    groups = {**GROUPS,"Previous workloads":last.runs.MODES,"Four new workloads":("edge",*runs.EXTRA),
              "All probed lengths":probes.MODES,
              "All other lengths":tuple(m for m in runs.MODES if m not in probes.MODES),"All":runs.MODES}
    return group_agreement(samples,groups,probes.BASE)


def group_agreement(samples,groups,baseline,engines=r.p.ENGINES):
    rows = []
    for title,modes in groups.items():
        for peer,name in ((False,baseline[:7]),(True,"Fastest peer")):
            results = [stable(samples,e,m,peer) for e in engines for m in modes]
            rows.append([title,name,*(results.count(k) for k in ("lead","loss","other"))])
    return r.table(["Fields","Reference","Slop faster","Slop slower","Other"],rows)


def ratios(samples):
    groups = {**GROUPS,"Previous workloads":last.runs.MODES,
              "Four new workloads":("edge",*runs.EXTRA),"All":runs.MODES}
    return group_ratios(samples,groups)


def group_ratios(samples,groups,engines=r.p.ENGINES):
    rows = []
    for title,modes in groups.items():
        row = [title,len(modes)*len(engines)]
        for tag in TESTS:
            for sides in (r.p.SIDES,(r.p.SIDES[0],),(r.p.SIDES[1],)):
                def med(e,m,n):
                    return median(r.timings(samples[tag],e,m,n,sides))
                result = geometric_mean(med(e,m,"Slop")/med(e,m,"Prior")
                                        for m in modes for e in engines)
                row.append(f"{result:.4f}")
        rows.append(row)
    return r.table(["Fields","Cases","First pooled","Normal","Reversed",
                    "Repeat pooled","Normal","Reversed"],rows)


def schedules(samples):
    rows = []
    for mode in LONG:
        for engine in r.p.ENGINES:
            row = [CASES[mode],r.LABELS[engine]]
            for tag in TESTS:
                for side in r.p.SIDES:
                    a,b = [median(r.timings(samples[tag],engine,mode,name,[side])) for name in ("Slop","Prior")]
                    row.append(f"{a:.3f} / {b:.3f}")
            rows.append(row)
    return r.table(["Bytes","Engine","First normal","First reversed","Repeat normal","Repeat reversed"],rows)


def probes_table(data,modes=probes.MODES):
    rows = []
    for name,spec in data["modules"].items():
        ratios = []
        outcomes = []
        for mode in modes:
            for engine in r.p.ENGINES:
                def med(label,sides=r.p.SIDES):
                    return median(r.timings(data,engine,mode,label,sides))
                base,trial = med("Prior"),med(name)
                ratios.append(trial/base)
                order = {r.rank(med(name,[side]),med("Prior",[side])) for side in r.p.SIDES}
                if abs(trial-base)>abs(base-med("Copy")) and order=={r.rank(trial,base)}:
                    outcomes.append(r.rank(trial,base))
        rows.append([name,spec["driver"]["bytes"],f"{geometric_mean(ratios):.4f}",
                     outcomes.count("lead"),outcomes.count("loss"),len(ratios)-len(outcomes)])
    return r.table(["Variant","Driver bytes","Time ratio","Faster","Slower","Other"],rows)


def diagnostics(root,build,versions,rebuilt):
    info = r.read(root/"compiled/diagnostics.json")
    diagnostic.validate(info,build,versions)
    if rebuilt and info!=r.read(runs.HERE/"diagnostics.json"):
        raise ValueError("Changed diagnostic results")
    rows = []
    for name,records in info["callers"].items():
        for label,row in records.items():
            rows.append([name,label,row["instruction_bytes"],row["comparisons"],row["masks"],
                         row["popcounts"],row["subtractions"],row["listing"]["sha256"][:12]])
    switches = []
    for name,records in info["switched"].items():
        for width,rec in records.items():
            switches.append([name,width,rec["caller"]["sha256"][:12],rec["helper"]["sha256"][:12],
                             "yes" if rec["inlined"] else "no"])
    sizes = [[name,spec["Prior"]["bytes"],spec["Slop"]["bytes"]] for name,spec in info["exports"].items()]
    totals = diagnostic.previous.totals().values()
    good,bad = (sum(v[k] for v in totals) for k in ("checked","faults"))
    return ["### Optimized callers in separate processes",
            r.table(["Build","First bytes","Code bytes","Compares","Masks","Population counts",
                     "Byte subtractions","Listing hash"],rows),
            "### After switching to the other workload",
            r.table(["Build","First bytes","Caller hash","Helper hash","Inlined"],switches),
            "## Direct export checks",
            f"Each engine checked {good:,} valid results and {bad} expected traps across six modules.",
            r.table(["Program","Prior bytes","Slop bytes"],sizes)]


def render(root=HISTORY,rebuilt=False):
    samples,build,versions = validate(root,rebuilt)
    warm = r.read(root/"warmup/runs.json")
    warmup.validate(warm,build,versions["node"])
    parts = ["## Compiled results",", ".join(f"{r.LABELS[k]} {versions[k]}" for k in r.p.ENGINES)+"."]
    parts += ["### Agreement across runs",
              "Both schedules must give the same direction in both runs. The margin between pooled medians "
              "must exceed the copy gap in each run. Other results include ties and small or inconsistent differences.",
              agreement(samples),
              "The first four groups divide the inputs by length. The next two compare coverage with the earlier study. The last split separates the workloads "
              "used to choose the code from the other workloads. Each split covers the same 88 cases.",
              "### Time ratios against bac82b8",
              "Each case has equal weight in the geometric mean of Slop time divided by bac82b8 time. "
              "Values below one mean less time. Pooled columns use all rounds in that run. "
              "Normal and reversed columns use each schedule separately. No cases are excluded for noise.",
              ratios(samples),
              "### Results by width",
              "The first two result columns below count engines with a lower or higher median than bac82b8 in "
              "both runs. Only the peer columns here also require agreement across schedules and both copy checks.",
              tables.agreement(samples,runs.MODES,CASES,r.COLUMNS),
              "### Order effects on fields that still call the helper",
              "Each cell gives the Slop and bac82b8 medians, in that order, in milliseconds per batch. "
              "The normal schedule starts with 128 bytes. The reversed schedule starts with 256 to 383 bytes.",
              schedules(samples)]
    for tag,title in zip(TESTS,("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title,*r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    host = warm["conditions"]
    checks = sum(t["data"]["checks"] for t in warm["trials"])
    parts += ["## Controlled warmup in Node",warmup.table(warm),
              f'The [eight processes](history/inline-blocks/warmup/runs.json) ran {checks:,} checks '
              f'on CPU {warm["affinity"][0]}. The monitor recorded {host["samples"]} observations. '
              'Flags include '+(", ".join(host["risks"]) or "none recorded")+".",
              "## Node machine code",tables.native_table(build,r.COLUMNS),
              *diagnostics(root,build,versions,rebuilt)]
    for tag,title in zip(TRIALS,("Inline lengths","Final vectors","Branch order"),strict=True):
        parts += ["## "+title,probes_table(samples[tag]),tables.probe_table(samples[tag],CASES)]
    parts += ["## Samples",tables.sample_table(samples,"inline-blocks")]
    return "\n\n".join(parts)


def hashes(root,trials=TRIALS):
    paths = ["compiled/builds.json","compiled/diagnostics.json",
             *(tag+"/runs.json" for tag in sorted((*TESTS,*trials,"warmup")))]
    return "".join(f"{sha256((root/path).read_bytes()).hexdigest()}  {path}\n" for path in paths)


def check_archive(root=HISTORY):
    if (root/"SHA256SUMS").read_text()!=hashes(root):
        raise ValueError("Changed inline count archive")


def published():
    check_archive()
    doc = (SRC/"inline-blocks.md").read_text().split("<!-- inline-blocks results -->\n\n",1)
    if len(doc)!=2 or render()+"\n"!=doc[1]:
        raise ValueError("Changed inline count results")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.input==HISTORY:
        check_archive()
    print(render(args.input,args.rebuilt))
