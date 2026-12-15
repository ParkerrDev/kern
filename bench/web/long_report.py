"""Verify the long-count study and generate the published tables."""
import argparse
from hashlib import sha256
from pathlib import Path
from statistics import geometric_mean,median

from build import SRC
from scan_vector_report import stable
import scan_report as r
import span_report as tables
import long_probes as probes
import long_pairs as pairs
import long_tail as tail
import long_exits as exits
import long_runs as runs
import long_diagnostics as diagnostics

HISTORY = SRC / "history/long-count"
TRIALS = {"probes":probes, "pairs":pairs, "tail":tail, "exits":exits}
TESTS = ("compiled","repeat")
CASES = {**r.CASES, "one":"16", "two":"32", "six":"96", "three":"48",
         "five":"80", "seven":"112", "upper":"64 to 127", "block":"128", "triple":"384",
         "double":"256 to 383","prefix":"512 to 639", "even":"256","large":"1024 to 1151"}
ORIGINAL = tuple(probes.MODES)
EXTRA = (*runs.EXTRA,*runs.SHORT)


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
    runs.study().controls(build)
    if build["modules"]["Prior"] != variants["Prior"] or build["modules"]["Slop"] != variants[runs.SELECTED]:
        raise ValueError("Compiled loop differs from probe")
    if rebuilt and build != r.read(runs.HERE / "builds.json"):
        raise ValueError("Changed compiler output or machine code")
    if set(runs.MODES) != set(ORIGINAL+EXTRA) or set(EXTRA) & probes.MODES.keys():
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


def agreement(samples):
    rows = []
    for title,modes in (("Probed lengths",ORIGINAL),("Other long fields",runs.EXTRA),
                        ("All long fields",(*ORIGINAL,*runs.EXTRA)),("Short fields",runs.SHORT),
                        ("All",runs.MODES)):
        for peer,name in ((False,probes.BASE[:7]),(True,"Fastest peer")):
            results = [stable(samples,e,m,peer) for e in r.p.ENGINES for m in modes]
            rows.append([title,name,*(results.count(k) for k in ("lead","loss","other"))])
    return r.table(["Fields","Reference","Slop faster","Slop slower","Other"],rows)


def probe_summary(data):
    rows,control = [],"Prior"
    for name,spec in data["modules"].items():
        ratios = []
        faster = slower = 0
        for mode in probes.MODES:
            for engine in r.p.ENGINES:
                def med(label,sides=r.p.SIDES):
                    return median(r.timings(data,engine,mode,label,sides))
                base,trial = med(control),med(name)
                ratios.append(trial/base)
                if abs(trial-base)<=abs(base-med("Copy")):
                    continue
                order = {r.rank(med(name,[side]),med(control,[side])) for side in r.p.SIDES}
                if order=={r.rank(trial,base)}:
                    faster += trial<base
                    slower += trial>base
        rows.append([name,spec["driver"]["bytes"],f"{geometric_mean(ratios):.4f}",faster,slower,
                     len(ratios)-faster-slower])
    return r.table(["Variant","Driver bytes","Time ratio","Faster","Slower","Other"],rows)


def diagnostic_tables(root,build,versions,rebuilt):
    data = r.read(root / "compiled/diagnostics.json")
    diagnostics.validate(data,build,versions)
    if rebuilt and data != r.read(runs.HERE / "diagnostics.json"):
        raise ValueError("Changed exports or optimized code")
    rows = []
    for name,widths in data["helpers"].items():
        for width,record in widths.items():
            rows.append([name,width,record["instruction_bytes"],record["comparisons"],
                         record["masks"],record["subtractions"],record["popcounts"]])
    sizes = []
    for name,record in data["exports"].items():
        sizes.append([name,record["Prior"]["bytes"],record["Slop"]["bytes"],
                      "yes" if record["Slop"]==record["Prior"] else "no"])
    counts = diagnostics.totals().values()
    valid = sum(row["checked"] for row in counts)
    traps = sum(row["faults"] for row in counts)
    return ["### Separate helpers after two warmup lengths",
            r.table(["Build","Warmup bytes","Code bytes","Compares","Masks","Byte subtractions",
                     "Population counts"],rows),
            "## Direct export checks",
            f"Each engine checked {valid:,} valid results and {traps} expected traps across six modules.",
            r.table(["General procedure","Prior bytes","Slop bytes","Identical modules"],sizes)]


def render(root=HISTORY, rebuilt=False):
    samples, build, versions = validate(root,rebuilt)
    parts = ["## Compiled results", ", ".join(f"{r.LABELS[e]} {versions[e]}" for e in r.p.ENGINES)+"."]
    parts += ["### Agreement across runs",
              "Each lead or loss must hold in all four schedules. Both pooled margins must exceed "
              "the respective copy gaps. Other results include ties, changes of order and small differences.",
              agreement(samples),
              "The next table breaks down results by width. The first two columns compare only the "
              "two pooled medians with 1744eaf. The peer columns also require agreement across schedules "
              "and margins larger than the copy gaps.",
              tables.agreement(samples,runs.MODES,CASES,r.COLUMNS)]
    for tag, title in zip(TESTS, ("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title, *r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    parts += ["## Node machine code",tables.native_table(build,r.COLUMNS),
              *diagnostic_tables(root,build,versions,rebuilt)]
    for tag, title in zip(TRIALS, ("Counter structure","Byte addition and tail","Loop exits","Final comparison of probes"),strict=True):
        parts += ["## "+title,probe_summary(samples[tag]),tables.probe_table(samples[tag],CASES)]
    parts += ["## Samples",tables.sample_table(samples,"long-count")]
    return "\n\n".join(parts)


def hashes(root):
    paths = ["compiled/builds.json","compiled/diagnostics.json",
             *(tag+"/runs.json" for tag in sorted((*TESTS,*TRIALS)))]
    return "".join(f"{sha256((root/path).read_bytes()).hexdigest()}  {path}\n" for path in paths)


def check_archive(root=HISTORY):
    if (root/"SHA256SUMS").read_text()!=hashes(root):
        raise ValueError("Changed long-count archive")


def published():
    check_archive()
    text = (SRC / "long-count.md").read_text().split("<!-- long-count results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed long-count results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.input==HISTORY:
        check_archive()
    print(render(args.input,args.rebuilt))
