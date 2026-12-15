"""Validate the address probes and both compiled comparisons."""
import argparse
from pathlib import Path

from build import SRC
import scan_report as r
import span_report as tables
import bound_probes as probes
import bound_address as late
import bound_runs as runs

HISTORY = SRC / "history/bounds"
TESTS = ("compiled","repeat")
CASES = {**r.CASES, "one":"16", "two":"32", "six":"96"}


def validate(root=HISTORY, rebuilt=False):
    samples, versions = {}, {}
    variants = {}
    for tag,study in (("probes",probes),("address",late)):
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
    for tag in TESTS:
        data = samples[tag] = r.read(root / tag / "runs.json")
        r.check_run(data,versions,runs.NAMES,runs.MODES,runs.sources,runs.ROUNDS,False)
        r.builds(tag,build,data,versions,probes.BASE,runs.NAMES)
    for side in r.p.SIDES:
        for engine in r.p.ENGINES:
            if samples["compiled"]["engines"][side][engine] == samples["repeat"]["engines"][side][engine]:
                raise ValueError("Duplicate run")
    return samples,build,versions


def render(root=HISTORY, rebuilt=False):
    samples, build, versions = validate(root,rebuilt)
    parts = ["## Compiled results", ", ".join(f"{r.LABELS[e]} {versions[e]}" for e in r.p.ENGINES)+"."]
    parts += ["### Agreement across runs",
              "The first two columns count engines where both Slop medians beat or trailed e8b6d51. "
              "The peer columns require the same result against the fastest peer in each of four schedules "
              "and a margin larger than the copy gap in both runs. Other results include ties, changes of "
              "order and small differences.",
              tables.agreement(samples,runs.MODES,CASES,r.COLUMNS)]
    for tag, title in zip(TESTS, ("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title, *r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    parts += ["## Node machine code",tables.native_table(build,r.COLUMNS),
              "## Bounds probes",tables.probe_table(samples["probes"],CASES),
              "## Address probes",tables.probe_table(samples["address"],CASES),
              "## Samples",tables.sample_table(samples,"bounds")]
    return "\n\n".join(parts)


def published():
    text = (SRC / "bounds.md").read_text().split("<!-- bound results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed bound results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
