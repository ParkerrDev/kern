"""Verify the length and store study and generate the published tables."""
import argparse
from hashlib import sha256
from pathlib import Path

from build import SRC
from scan_vector_report import stable
import scan_report as r
import span_report as tables
import placement_probes as probes
import placement_guard as guard
import placement_runs as runs
import placement_diagnostics as diagnostics

HISTORY = SRC / "history/placement"
TRIALS = {"probes":probes, "guard":guard}
TESTS = ("compiled","repeat")
CASES = {**r.CASES, "one":"16", "two":"32", "six":"96", "three":"48",
         "five":"80", "seven":"112", "upper":"64 to 127"}
ORIGINAL = tuple(probes.MODES)
EXTRA = ("middle","wide","five","seven","upper")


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
    for title,modes in (("Probed widths",ORIGINAL),("Other widths",EXTRA),("All",runs.MODES)):
        for peer,name in ((False,probes.BASE[:7]),(True,"Fastest peer")):
            results = [stable(samples,e,m,peer) for e in r.p.ENGINES for m in modes]
            rows.append([title,name,*(results.count(k) for k in ("lead","loss","other"))])
    return r.table(["Fields","Reference","Slop faster","Slop slower","Other"],rows)


def export_table(root,build,versions,rebuilt):
    data = r.read(root / "compiled/diagnostics.json")
    diagnostics.validate(data,build,versions)
    if rebuilt and data != r.read(runs.HERE / "diagnostics.json"):
        raise ValueError("Changed exports or optimized listings")
    helpers = []
    for name,widths in data["helpers"].items():
        for width,record in widths.items():
            helpers.append([name,width,record["instruction_bytes"],record["comparisons"],
                            record["masks"],record["subtractions"],record["popcounts"]])
    rows = []
    for (cap,mask),row in zip(diagnostics.CASES,data["modules"].values(),strict=True):
        rows.append([cap,"none" if mask is None else mask,row["Prior"]["module"]["bytes"],
                     row["Slop"]["module"]["bytes"],"yes" if row["Slop"]["helper"] else "no"])
    total = sum(sum(v.values()) for v in diagnostics.expected().values())
    return ["### Separate count helpers after longer warmups",
            r.table(["Build","Warmup bytes","Code bytes","Compares","Masks","Byte subtractions",
                     "Population counts"],helpers),
            "## Small exported programs",
            f"Each engine passed {total:,} checks on both sets of exports combined. "
            "Sizes cover the entire module. Every previous caller used the helper on one branch.",
            r.table(["Capacity","Mask","Prior bytes","Slop bytes","Slop calls helper"],rows)]


def render(root=HISTORY, rebuilt=False):
    samples, build, versions = validate(root,rebuilt)
    parts = ["## Compiled results", ", ".join(f"{r.LABELS[e]} {versions[e]}" for e in r.p.ENGINES)+"."]
    parts += ["### Agreement across runs",
              "Each lead or loss must hold in all four schedules. Both pooled margins must exceed "
              "the respective copy gaps. Other results include ties, changes of order and small differences.",
              agreement(samples),
              "The next table breaks down results by width. The first two columns compare only the "
              "two pooled medians with d851506. The peer columns also require agreement across schedules "
              "and margins larger than the copy gaps.",
              tables.agreement(samples,runs.MODES,CASES,r.COLUMNS)]
    for tag, title in zip(TESTS, ("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title, *r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    parts += ["## Node machine code",tables.native_table(build,r.COLUMNS),
              *export_table(root,build,versions,rebuilt)]
    for tag, title in zip(TRIALS, ("Store address and result","Length checks"),strict=True):
        parts += ["## "+title,tables.probe_table(samples[tag],CASES)]
    parts += ["## Samples",tables.sample_table(samples,"placement")]
    return "\n\n".join(parts)


def check_archive(root=HISTORY):
    paths = ["compiled/builds.json","compiled/diagnostics.json",
             *(tag+"/runs.json" for tag in sorted((*TESTS,*TRIALS)))]
    expected = "".join(f"{sha256((root/path).read_bytes()).hexdigest()}  {path}\n" for path in paths)
    if (root/"SHA256SUMS").read_text() != expected:
        raise ValueError("Changed placement archive")


def published():
    check_archive()
    text = (SRC / "placement.md").read_text().split("<!-- placement results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed placement results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    if args.input==HISTORY:
        check_archive()
    print(render(args.input,args.rebuilt))
