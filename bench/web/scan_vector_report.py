"""Check the variable-length SIMD study and generate the published tables."""
import argparse
from pathlib import Path
from statistics import median

from build import SRC
import scan_report as r
import span_report as tables
import vector_probes as probes
import vector_pairs as pairs
import vector_split as split
import vector_runs as runs
import vector_code as code

HISTORY = SRC / "history/vectors"
TRIALS = {"probes":probes, "pairs":pairs, "split":split}
TESTS = ("compiled","repeat")
CASES = {**r.CASES, "one":"16", "two":"32", "six":"96", "three":"48",
         "five":"80", "seven":"112", "upper":"64 to 127"}
ORIGINAL = (*probes.MODES, "wide")
EXTRA = ("three","five","seven","upper")


def validate(root=HISTORY, rebuilt=False):
    samples, versions, variants = {}, {}, {}
    for tag,study in TRIALS.items():
        trial = samples[tag] = r.read(root / tag / "runs.json")
        r.check_run(trial,versions,study.NAMES,probes.MODES,study.sources,probes.ROUNDS,True)
        modules = trial["modules"]
        if len({spec["driver"]["sha256"] for spec in modules.values()}) != len(modules)-1:
            raise ValueError("Duplicate probe")
        for name,spec in modules.items():
            if variants.setdefault(name,spec) != spec:
                raise ValueError("Changed probe across studies")
        if rebuilt and modules != study.variants()[1]:
            raise ValueError("Changed probes")

    build = r.read(root / "compiled/builds.json")
    runs.controls(build)
    if build["modules"]["Prior"] != variants["Prior"] or build["modules"]["Slop"] != variants[runs.SELECTED]:
        raise ValueError("Compiled loop differs from probe")
    if rebuilt and build != r.read(runs.HERE / "builds.json"):
        raise ValueError("Changed compiler output or machine code")
    if tuple(runs.MODES) != ORIGINAL+EXTRA or set(EXTRA) & probes.MODES.keys():
        raise ValueError("Changed additional workloads")
    for tag in TESTS:
        data = samples[tag] = r.read(root / tag / "runs.json")
        r.check_run(data,versions,runs.NAMES,runs.MODES,runs.sources,runs.ROUNDS,False)
        r.builds(tag,build,data,versions,probes.BASE,runs.NAMES)
    for side in r.p.SIDES:
        for engine in r.p.ENGINES:
            if samples["compiled"]["engines"][side][engine] == samples["repeat"]["engines"][side][engine]:
                raise ValueError("Duplicate run")
    return samples,build,versions


def stable(samples, engine, mode, peer):
    # Apply the same order and duplicate checks to the prior compiler
    # and to the best peer. Use each schedule's own fastest peer.
    verdicts = set()
    for tag in TESTS:
        data = samples[tag]
        for sides in (r.p.SIDES, (r.p.SIDES[0],), (r.p.SIDES[1],)):
            med = {name:median(r.timings(data,engine,mode,name,sides)) for name in r.COLUMNS}
            other = min(med[n] for n in r.PEERS) if peer else med["Prior"]
            if len(sides)==2:
                gap = max(abs(med["Slop"]-med["Copy"]),abs(med["C"]-med["C++"]))
                if abs(med["Slop"]-other) <= gap:
                    return "other"
            verdicts.add(r.rank(med["Slop"],other))
    return next(iter(verdicts)) if len(verdicts)==1 else "other"


def agreement(samples):
    rows = []
    for title,modes in (("Previous widths",ORIGINAL),("Additional widths",EXTRA),("All",runs.MODES)):
        for peer,name in ((False,probes.BASE[:7]),(True,"Fastest peer")):
            results = [stable(samples,e,m,peer) for e in r.p.ENGINES for m in modes]
            rows.append([title,name,*(results.count(k) for k in ("lead","loss","other"))])
    return r.table(["Fields","Reference","Slop faster","Slop slower","Other"],rows)


def width_table(root, build, rebuilt):
    data = r.read(root / "compiled/widths.json")
    code.validate(data,build)
    if rebuilt and data != r.read(runs.HERE / "widths.json"):
        raise ValueError("Changed optimized width listings")
    rows = []
    for name, widths in data["callers"].items():
        listings = {row["listing"]["sha256"] for row in widths.values()}
        def values(key):
            return ", ".join(str(n) for n in sorted({row[key] for row in widths.values()}))
        rows.append([name,len(listings),values("instruction_bytes"),values("broadcasts"),values("popcounts")])
    return r.table(["Caller","Distinct listings","Instruction bytes","Byte broadcasts","Population counts"],rows)


def render(root=HISTORY, rebuilt=False):
    samples, build, versions = validate(root,rebuilt)
    parts = ["## Compiled results", ", ".join(f"{r.LABELS[e]} {versions[e]}" for e in r.p.ENGINES)+"."]
    parts += ["### Agreement across runs",
              "Each lead or loss must hold in all four schedules. Both pooled margins must exceed "
              "the respective copy gaps. Other results include ties, changes of order and small differences.",
              agreement(samples),
              "The next table breaks down results by width. The first two columns compare only the "
              "two pooled medians with ea8590f. The peer columns also require agreement across schedules "
              "and margins larger than the copy gaps.",
              tables.agreement(samples,runs.MODES,CASES,r.COLUMNS)]
    for tag, title in zip(TESTS, ("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title, *r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    parts += ["## Node machine code",tables.native_table(build,r.COLUMNS),
              "### Separate warmups at every multiple of 16 from 16 to 112 bytes",
              width_table(root,build,rebuilt)]
    for tag, title in zip(TRIALS, ("Full vectors","Pairs and early exits","Result and branch order"),strict=True):
        parts += ["## "+title,tables.probe_table(samples[tag],CASES)]
    parts += ["## Samples",tables.sample_table(samples,"vectors")]
    return "\n\n".join(parts)


def published():
    text = (SRC / "vector-scans.md").read_text().split("<!-- vector scan results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed vector scan results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
