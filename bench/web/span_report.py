"""Validate the two compiled comparisons and the four exploratory studies."""
import argparse
from pathlib import Path
from statistics import median

from build import SRC
import scan_report as r
import span_probes as spans
import span_stores as stores
import span_edges as edges
import span_packed as packed
import span_runs as runs

HISTORY = SRC / "history/spans"
PROBES = {"groups":spans, "stores":stores, "edges":edges, "packed":packed}
TESTS = ("compiled","repeat")
CASES = {**r.CASES, "upper":"256 to 383", "large":"512 to 639", "block":"1920 to 2047"}
COLUMNS = ("Slop","Prior","Base",*r.PEERS,"Copy")


def validate(root=HISTORY, rebuilt=False):
    experiments, versions, known = {}, {}, {}
    for tag, probe in PROBES.items():
        data = experiments[tag] = r.read(root / tag / "runs.json")
        modes = packed.MODES if tag == "packed" else spans.MODES
        r.check_run(data,versions,probe.NAMES,modes,probe.sources,spans.ROUNDS,True)
        for name, spec in data["modules"].items():
            if known.setdefault(name, spec) != spec:
                raise ValueError(f"Different {name} across probes")
        if rebuilt and probe.variants()[1] != data["modules"]:
            raise ValueError(f"Different rebuilt {tag} probes")

    build = r.read(root / "compiled/builds.json")
    runs.controls(build)
    if build["modules"]["Prior"] != known["Prior"] or build["modules"]["Slop"] != known[runs.SELECTED]:
        raise ValueError("Compiled loop differs from selected probe")
    if rebuilt and build != r.read(runs.HERE / "builds.json"):
        raise ValueError("Changed compiler output or machine code")
    for tag in TESTS:
        data = experiments[tag] = r.read(root / tag / "runs.json")
        r.check_run(data,versions,runs.NAMES,runs.MODES,runs.sources,runs.ROUNDS,False)
        r.builds(tag,build,data,versions,spans.BASE,runs.NAMES)
    for engine in r.p.ENGINES:
        for side in r.p.SIDES:
            if experiments["compiled"]["engines"][side][engine] == experiments["repeat"]["engines"][side][engine]:
                raise ValueError("Duplicate run")
    return experiments,build,versions


def against_base(sample):
    details = []
    for mode in runs.MODES:
        values = []
        for engine in r.p.ENGINES:
            med = r.verdicts(sample,engine,mode,COLUMNS)[0]
            change = 100*(med["Slop"]/med["Base"]-1)
            if change == 0:
                values.append("tie")
            elif abs(change) < 0.05:
                values.append("under 0.05% "+("lower" if change < 0 else "higher"))
            else:
                values.append(f"{change:+.1f}%")
        details.append([CASES[mode],*values])
    return r.table(["Bytes",*(r.LABELS[e] for e in r.p.ENGINES)],details)


def agreement(samples, modes=runs.MODES, cases=CASES, columns=COLUMNS):
    rows = []
    totals = [0]*5
    for mode in modes:
        counts = [0]*5
        for engine in r.p.ENGINES:
            a, b = [r.verdicts(samples[tag],engine,mode,columns) for tag in TESTS]
            # Compare the relation to the best peer in each schedule, even
            # when a different peer has the smallest median in that order.
            _, _, one, _, _, within_a, stable_a, prior_a = a
            _, _, two, _, _, within_b, stable_b, prior_b = b
            clear = stable_a and stable_b and not (within_a or within_b) and one == two
            counts[0] += prior_a == prior_b == "lead"
            counts[1] += prior_a == prior_b == "loss"
            counts[2] += clear and one == "lead"
            counts[3] += clear and one == "loss"
            counts[4] += not clear
        rows.append([cases[mode],*counts])
        totals = [a+b for a,b in zip(totals,counts,strict=True)]
    return r.table(["Bytes","Faster twice","Slower twice","Slop led peers","Slop trailed peers","Other peer results"],
                   [*rows, ["Total",*totals]])


def native_table(build, columns):
    rows = []
    for name in columns:
        info = build["native"][name]
        rows.append([name,build["original"][name]["bytes"],info["driver"]["bytes"],
                     info["instruction_bytes"],info["comparisons"],info["masks"],info["popcounts"]])
    return r.table(["Build","Program","Driver","Loop","Compares","Masks","Population counts"],rows)


def probe_table(data, cases):
    rows = []
    for mode in data["modes"]:
        for engine in r.p.ENGINES:
            medians = [f"{median(r.timings(data,engine,mode,n)):.3f}" for n in data["modules"]]
            rows.append([cases[mode],r.LABELS[engine],*medians])
    return r.table(["Bytes","Engine",*data["modules"]],rows)


def sample_table(samples, folder):
    rows = []
    for tag, data in samples.items():
        checks = sum(t["checks"] for engines in data["engines"].values() for t in engines.values())
        host = data["conditions"]
        rows.append([f"[{tag}](history/{folder}/{tag}/runs.json)",data["affinity"][0],
                     f"{checks:,}",host["samples"],", ".join(host["risks"]) or "none recorded"])
    return r.table(["Run","CPU","Checks","Host samples","Flags"],rows)


def render(root=HISTORY, rebuilt=False):
    samples, build, versions = validate(root,rebuilt)
    parts = ["## Compiled results", ", ".join(f"{r.LABELS[e]} {versions[e]}" for e in r.p.ENGINES)+"."]
    parts += ["### Agreement across runs",
              "The first two columns count engines with lower or higher Slop medians than 86120b7 in both runs. "
              "The peer columns require the same direction against the fastest peer in all four schedules and "
              "a pooled difference larger than the copy gap in each run. Other peer results include ties, "
              "changes of order and small differences. This is a descriptive check on this host.",
              agreement(samples)]
    for tag, title in zip(TESTS, ("First comparison","Same binaries in a second run"),strict=True):
        data = samples[tag]
        parts += ["### "+title, *r.comparisons(data,runs.MODES,CASES,spans.BASE[:7],COLUMNS),
                  "Median time change against b700700", against_base(data)]
    parts += ["## Node machine code",native_table(build,COLUMNS)]
    for tag, title in zip(PROBES,("Larger groups","Store checks","Field ends","Packed comparisons"),strict=True):
        parts += ["## "+title,probe_table(samples[tag],CASES)]
    parts += ["## Samples",sample_table(samples,"spans")]
    return "\n\n".join(parts)


def published():
    text = (SRC / "spans.md").read_text().split("<!-- span results -->\n\n",1)[1]
    if render()+"\n" != text:
        raise ValueError("Changed span results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=HISTORY)
    cli.add_argument("--rebuilt",action="store_true")
    args = cli.parse_args()
    print(render(args.input,args.rebuilt))
