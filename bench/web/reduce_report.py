"""Validate and render the single-site count study from the archived records."""
import argparse
import json
from pathlib import Path
from statistics import median

from build import SRC
import block_report as last
from block_report import CASES, TESTS, stable
import reduce_diagnostics as diagnostic
import reduce_probes as probes
import reduce_runs as runs
import reduce_warmup as warmup
import scan_report as r
import span_report as tables

HISTORY = SRC/"history/reduction"
GROUPS = {**last.GROUPS,"Probed lengths":probes.MODES,
          "Other lengths":tuple(m for m in runs.MODES if m not in probes.MODES),"All":runs.MODES}


def validate(root=HISTORY,rebuilt=False):
    earlier = json.loads(probes.ARCHIVE.with_name("runs.json").read_text())
    if (list(earlier["modes"].items())!=[(k,list(v)) for k,v in runs.MODES.items()]
            or earlier["rounds"]!=runs.ROUNDS):
        raise ValueError("Changed baseline workloads")
    return last.validate_rows(root,rebuilt,runs,runs.TRIALS)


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
    for name,records in info["callers"].items():
        for label,row in records.items():
            digest = row["listing"]["sha256"]
            code = "\n".join(info["listings"][digest])
            rows.append([name,label,row["instruction_bytes"],row["comparisons"],row["masks"],
                         row["popcounts"],row["subtractions"],code.count("vpextrd"),
                         code.count("vpextrq"),digest[:12]])
    switches = []
    for name,records in info["switched"].items():
        for width,rec in records.items():
            decision = "No call"
            if "inlined" in rec:
                decision = "Inlined" if rec["inlined"] else "Separate"
            switches.append([name,width,rec["caller"]["sha256"][:12],decision])
    sizes = [[name,spec["Prior"]["bytes"],spec["Slop"]["bytes"]] for name,spec in info["exports"].items()]
    totals = diagnostic.previous.totals().values()
    good,bad = (sum(v[k] for v in totals) for k in ("checked","faults"))
    return ["### Optimized callers in separate processes",
            r.table(["Build","First bytes","Code bytes","Compares","Masks","Popcounts",
                     "Byte subtractions","vpextrd","vpextrq","Listing hash"],rows),
            "### After switching to the other workload",
            r.table(["Build","First bytes","Caller hash","Counter"],switches),
            "## Direct export checks",
            f"Each engine checked {good:,} valid results and {bad} expected traps across six modules.",
            r.table(["Program","Prior bytes","Slop bytes"],sizes)]


def render(root=HISTORY,rebuilt=False):
    samples,build,versions = validate(root,rebuilt)
    warm = r.read(root/"warmup/runs.json")
    warmup.validate(warm,build,versions["node"])
    parts = ["## Compiled results",", ".join(f"{r.LABELS[k]} {versions[k]}" for k in r.p.ENGINES)+".",
             "### Agreement across runs",
             "Both schedules must agree in both runs. In each run the difference between pooled medians "
             "must exceed the copy gap. Other results include ties and small or inconsistent differences.",
             last.group_agreement(samples,GROUPS,probes.BASE),
             "The first four groups separate the inputs by field length. The next two split the same "
             "88 cases into the 24 used during selection and the other 64.",
             "### Repeatable losses in milliseconds per batch",losses(samples),
             "### Time ratios against 1bcd636",
             "Each case contributes equally to the geometric mean of Slop time divided by prior time. "
             "Below one means less time. Pooled columns use all rounds in that run. Normal and reversed "
             "columns use each order separately. All cases are included.",
             last.group_ratios(samples,GROUPS),
             "### Results by width",
             "The first two counts use just the pooled medians against 1bcd636 in the two runs. "
             "The peer columns also require both schedules and both copy checks.",
             tables.agreement(samples,runs.MODES,CASES,r.COLUMNS),
             "### Order effects at 256 bytes and above",
             "Each cell gives the Slop and 1bcd636 medians in milliseconds per batch. The normal "
             "schedule starts at 128 bytes and the reversed schedule starts at 256 to 383 bytes.",
             last.schedules(samples)]
    for tag,title in zip(TESTS,("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title,*r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    host = warm["conditions"]
    checks = sum(t["data"]["checks"] for t in warm["trials"])
    parts += ["## Controlled warmup in Node",warmup.table(warm),
              f'The [eight processes](history/reduction/warmup/runs.json) ran {checks:,} checks '
              f'on CPU {warm["affinity"][0]}. The monitor recorded {host["samples"]} observations. '
              'Flags include '+(", ".join(host["risks"]) or "none recorded")+".",
              "## Node machine code",tables.native_table(build,r.COLUMNS),
              *diagnostics(root,build,versions,rebuilt)]
    for tag,title in zip(runs.TRIALS,("Reduction","Loop steps","Inlining"),strict=True):
        parts += ["## "+title,last.probes_table(samples[tag],probes.MODES),tables.probe_table(samples[tag],CASES)]
    parts += ["## Samples",tables.sample_table(samples,"reduction")]
    return "\n\n".join(parts)


def hashes(root):
    return last.hashes(root,runs.TRIALS)


def check_archive(root=HISTORY):
    if (root/"SHA256SUMS").read_text()!=hashes(root):
        raise ValueError("Changed reduction archive")


def published():
    check_archive()
    doc = (SRC/"reduction.md").read_text().split("<!-- reduction results -->\n\n",1)
    if len(doc)!=2 or render()+"\n"!=doc[1]:
        raise ValueError("Changed reduction results")


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input",type=Path,default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.input==HISTORY:
        check_archive()
    print(render(args.input,args.rebuilt))
