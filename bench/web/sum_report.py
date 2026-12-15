"""Validate the sum probes and both compiled comparisons."""
import argparse
from pathlib import Path

from build import SRC
import scan_report as r
import span_report as tables
import sum_probes as probes
import sum_runs as runs

HISTORY = SRC / "history/sums"
TESTS = ("compiled","repeat")
CASES = {**r.CASES, "one":"16", "two":"32", "six":"96"}


def previous_sdk(current):
    from footprint import COLUMNS, FILTERS, POINTS, WINDOWS
    # The field study timed two older SIMD binaries. Match its evidence
    # before using the new modules for distribution size measurements.
    archive = HISTORY.parent / probes.BASE[:7]
    package = r.read(archive / "footprint.json")["current"]
    native = r.read(archive / "sdk-v8.json")["runs"]["current"]
    previous = package["modules"]
    if package["sha256"] != "88e6e85f837106a213a32be1fff89a89ffc017a0a97cc06f18fa400110165a33":
        raise ValueError("Changed archived SDK")
    if previous.keys() | COLUMNS | FILTERS | POINTS | WINDOWS != current.keys() or native.keys() != previous.keys():
        raise ValueError("Changed SDK file set")
    counters = {"count.wasm","count-vector.wasm","linecount-chunks.wasm","linecount-chunks-vector.wasm"}
    for name, old in previous.items():
        new = current[name]
        if native[name]["sha256"] != old["sha256"]:
            raise ValueError("Changed archived code measurement")
        if name in counters:
            if new["bytes"] != old["bytes"]-11 or new["sha256"] == old["sha256"]:
                raise ValueError(f"Expected a smaller checked sum in {name}")
        elif old != new:
            raise ValueError(f"Unexpected SDK change in {name}")
    return previous


def validate(root=HISTORY, rebuilt=False):
    samples, versions = {}, {}
    trial = samples["probes"] = r.read(root / "probes/runs.json")
    r.check_run(trial,versions,probes.NAMES,probes.MODES,probes.sources,probes.ROUNDS,True)
    variants = trial["modules"]
    if len({spec["driver"]["sha256"] for spec in variants.values()}) != len(variants)-1:
        raise ValueError("Duplicate probe")
    if rebuilt and variants != probes.variants()[1]:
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
              "The first two columns count engines where both Slop medians beat or trailed d6b8c9c. "
              "The peer columns require the same result against the fastest peer in each of four schedules "
              "and a margin larger than the copy gap in both runs. Other results include ties, changes of "
              "order and small differences.",
              tables.agreement(samples,runs.MODES,CASES,r.COLUMNS)]
    for tag, title in zip(TESTS, ("First comparison","Same binaries in a second run"),strict=True):
        parts += ["### "+title, *r.comparisons(samples[tag],runs.MODES,CASES,probes.BASE[:7])]
    parts += ["## Node machine code",tables.native_table(build,r.COLUMNS),
              "## Arithmetic probes",tables.probe_table(samples["probes"],CASES),
              "## Samples",tables.sample_table(samples,"sums")]
    return "\n\n".join(parts)


def published():
    text = (SRC / "sums.md").read_text().split("<!-- sum results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed sum results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
