"""Validate and render the vector exit and alignment study from the archived records."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from statistics import median

from build import SRC
import block_report as last
from block_report import TESTS, stable
import exit_diagnostics as diagnostic
import exit_probes as probes
import exit_runs as runs
import exit_review as review
import exit_warmup as warmup
import scan_report as r
import span_report as tables

HISTORY = SRC/"history/vector-exits"
CASES = {**last.CASES,"couple":"16 or 32","stepped":"16 to 64 by 16","complete":"16 to 128 by 16",
         "fringe":"8 to 39","later":"640 to 767","at768":"768 to 895","around":"2032 to 2063",
         "limit":"2048","twice":"2048 to 2175"}
FIELDS = {**last.GROUPS,"New short mixes":("couple","stepped","complete","fringe"),
          "New long fields":("at768","around","limit","twice")}
PROBED = set(probes.MODES) | runs.align.MODES.keys()
GROUPS = {**FIELDS,"Previous workloads":runs.last.MODES,"All new workloads":runs.EXTRA,
          "Probed lengths":tuple(m for m in runs.MODES if m in PROBED),
          "Other lengths":tuple(m for m in runs.MODES if m not in PROBED),"All":runs.MODES}


def validate(root=HISTORY,rebuilt=False):
    earlier = json.loads(probes.ARCHIVE.with_name("runs.json").read_text())
    if (list(earlier["modes"].items())!=[(k,list(v)) for k,v in runs.MODES.items() if k not in runs.EXTRA]
            or earlier["rounds"]!=runs.ROUNDS):
        raise ValueError("Changed baseline workloads")
    return last.validate_rows(root,rebuilt,runs,runs.TRIALS,FIELDS,runs.EXTRA)


def losses(samples):
    rows = []
    for peer in (False,True):
        for mode in runs.MODES:
            for engine in r.p.ENGINES:
                if stable(samples,engine,mode,peer)!="loss":
                    continue
                row = ["Fastest peer" if peer else probes.BASE[:7],CASES[mode],r.LABELS[engine]]
                for tag in TESTS:
                    def med(name):
                        return median(r.timings(samples[tag],engine,mode,name))
                    names = r.PEERS if peer else ("Prior",)
                    best = min(med(n) for n in names)
                    row += [f'{med("Slop"):.3f}',f"{best:.3f}",", ".join(n for n in names if med(n)==best)]
                rows.append(row)
    if not rows:
        return "No losses passed both checks."
    return r.table(["Against","Bytes","Engine","First Slop","First best","Build",
                    "Repeat Slop","Repeat best","Build"],rows)


def diagnostics(root,build,versions,rebuilt):
    info = r.read(root/"compiled/diagnostics.json")
    diagnostic.validate(info,build,versions)
    if rebuilt and info!=r.read(runs.HERE/"diagnostics.json"):
        raise ValueError("Changed diagnostic results")
    rows = []
    for name,records in {**info["callers"],"C and C++ counter":{"64":info["clang"]}}.items():
        for label,row in records.items():
            digest = row["listing"]["sha256"]
            code = "\n".join(info["listings"][digest])
            rows.append([name,label,row["instruction_bytes"],row["comparisons"],row["masks"],
                         row["popcounts"],row["subtractions"],code.count("vpextrd"),
                         code.count("vpextrq"),digest[:12]])
    sizes = [[name,spec["Prior"]["bytes"],spec["Slop"]["bytes"]] for name,spec in info["exports"].items()]
    totals = diagnostic.totals().values()
    good,bad = (sum(v[k] for v in totals) for k in ("checked","faults"))
    return ["### Optimized callers and the separate Clang counter",
            r.table(["Build","First bytes","Code bytes","Compares","Masks","Popcounts",
                     "Byte subtractions","vpextrd","vpextrq","Listing hash"],rows),
            "## Direct export checks",
            f"Each engine checked {good:,} valid results and {bad} expected traps across six modules.",
            r.table(["Program","Prior bytes","Slop bytes"],sizes)]


def sensitivity(samples):
    extra = samples["review"]
    records,totals = [],[]
    for engine in review.ENGINES:
        filtered = {"compiled":samples["repeat"],"repeat":extra}
        for peer,reference in ((False,probes.BASE[:7]),(True,"Fastest peer")):
            before = [stable(samples,engine,m,peer) for m in runs.MODES]
            after = [stable(filtered,engine,m,peer) for m in runs.MODES]
            agreed = [a if a==b else "other" for a,b in zip(before,after,strict=True)]
            totals.append([r.LABELS[engine],reference,before.count("lead"),before.count("loss"),
                           agreed.count("lead"),agreed.count("loss"),agreed.count("other")])
        for mode in runs.MODES:
            med,best,_,_,gap,_,_,_ = r.verdicts(extra,engine,mode)
            names = ", ".join(n for n in r.PEERS if med[n]==med[best])
            records.append([r.LABELS[engine],CASES[mode],f'{med["Slop"]:.3f}',f'{med["Prior"]:.3f}',
                            f"{med[best]:.3f}",names,f"{gap:.3f}",
                            stable(filtered,engine,mode,False),stable(filtered,engine,mode,True)])
    others = tuple(engine for engine in r.p.ENGINES if engine not in review.ENGINES)
    groups = {"All except WebKit":runs.MODES}
    return ["### Excluding WebKit from both full runs",
            last.group_agreement(samples,groups,probes.BASE,others),
            last.group_ratios(samples,groups,others),
            "### Sensitivity to the additional WebKit run",
            r.table(["Engine","Against","Leads in both","Losses in both","Leads in all three","Losses in all three","Other after three"],totals),
            "The first pair of counts covers both full runs. The next pair requires all three. "
            "The medians below come from the additional run alone. The last two columns use only "
            "the repeat and the additional run, excluding the first run entirely.",
            r.table(["Engine","Bytes","Slop","Prior","Fastest","Peer","Copy gap","vs prior","vs peers"],records)]


def render(root=HISTORY,rebuilt=False):
    samples,build,versions = validate(root,rebuilt)
    review.validate(root,samples,build,versions)
    warm = r.read(root/"warmup/runs.json")
    warmup.validate(warm,build,versions["node"])
    parts = ["## Compiled results",", ".join(f"{r.LABELS[k]} {versions[k]}" for k in r.p.ENGINES)+".",
             "### Agreement across runs",
             "Both schedules must agree in both runs. In each run the difference between pooled medians "
             "must exceed the copy gap. Other results include ties and small or inconsistent differences.",
             last.group_agreement(samples,GROUPS,probes.BASE),
             "The first six groups partition all 120 cases. The next two compare the original 88 cases "
             "and the 32 added here. The last split groups lengths by whether a probe timed them.",
             "### Repeatable losses in milliseconds per batch",losses(samples),
             "### Time ratios against c9733e0",
             "Each case contributes equally to the geometric mean of Slop time divided by prior time. "
             "Below one means less time. Pooled columns use all rounds in that run. Normal and reversed "
             "columns use each order separately. All cases are included.",
             last.group_ratios(samples,GROUPS),
             "### Results by width",
             "The first two counts use just the pooled medians against c9733e0 in the two runs. "
             "The peer columns also require both schedules and both copy checks.",
             tables.agreement(samples,runs.MODES,CASES,r.COLUMNS),
             "### Order effects on the six previous long workloads",
             "Each cell gives the Slop and c9733e0 medians in milliseconds per batch. The normal "
             "schedule starts at 128 bytes and the reversed schedule starts at 256 to 383 bytes.",
             last.schedules(samples)]
    for tag,title in zip(TESTS,("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title,*r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    parts += sensitivity(samples)
    host = warm["conditions"]
    checks = sum(t["data"]["checks"] for t in warm["trials"])
    parts += ["## Controlled warmup in Node",warmup.table(warm),
              f'The [eight processes](history/vector-exits/warmup/runs.json) ran {checks:,} checks '
              f'on CPU {warm["affinity"][0]}. The monitor recorded {host["samples"]} observations. '
              'Flags include '+(", ".join(host["risks"]) or "none recorded")+".",
              "## Node machine code",tables.native_table(build,r.COLUMNS),
              *diagnostics(root,build,versions,rebuilt)]
    for tag,title in zip(runs.TRIALS,("Early exits","Whole vectors","Alignment","Combined changes"),strict=True):
        parts += ["## "+title,last.probes_table(samples[tag],samples[tag]["modes"]),tables.probe_table(samples[tag],CASES)]
    parts += ["## Samples",tables.sample_table(samples,"vector-exits")]
    return "\n\n".join(parts)


def hashes(root):
    name = "review/windows.json"
    return last.hashes(root,(*runs.TRIALS,"review"))+f"{sha256((root/name).read_bytes()).hexdigest()}  {name}\n"


def check_archive(root=HISTORY):
    if (root/"SHA256SUMS").read_text()!=hashes(root):
        raise ValueError("Changed vector exit archive")


def published():
    check_archive()
    doc = (SRC/"vector-exits.md").read_text().split("<!-- vector-exits results -->\n\n",1)
    if len(doc)!=2 or render()+"\n"!=doc[1]:
        raise ValueError("Changed vector exit results")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.input==HISTORY:
        check_archive()
    print(render(args.input,args.rebuilt))
