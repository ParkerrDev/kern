"""Check Node copy phases and end-to-end worker calls against the same builds."""
from math import isclose, isfinite
from statistics import median
from zipfile import ZipFile

from carry import COUNT, EXTRA, PEERS
import delivery
from events import ROUNDS, SDK
from events_report import check_runs, paired, schedule
from footprint import ARCHIVE
from normalize_report import check_host, read
import pages
from prior_sdk import before_vectors


def builds(names):
    records = read("unroll-forward.json")["modules"]["i64"]
    return {name: {k: records[name][k] for k in ("bytes", "sha256")} for name in names}


def validate():
    runs = [read(f"delivery-{side}.json") for side in ("forward", "reverse")]
    check_runs(runs, delivery.LABELS, COUNT, runs[0], builds(delivery.NAMES), before_vectors(delivery.sources()))
    with ZipFile(ARCHIVE) as sdk:
        for name in delivery.BINDINGS:
            if (SDK / name).read_bytes() != sdk.read("slop-web/" + name):
                raise ValueError(f"Current binding differs from the SDK for {name}")
    return runs


def diagnostic(table, reference):
    data = read("pages.json")
    check_host(data, False, ("node",))
    runs = data["engines"]["node"]
    if (data["sources"] != pages.sources() or data["modules"] != builds(pages.NAMES) or
            data["affinity"] != reference["affinity"] or len(runs) != 2):
        raise ValueError("Unexpected diagnostic setup")
    all_samples = {k: [] for k in pages.LABELS}
    for reverse, run in enumerate(runs):
        if (run["version"] != reference["engines"]["node"]["version"] or run["count"] != COUNT or
                run["order"] != schedule(reverse, pages.LABELS) or list(run["samples"]) != pages.LABELS or
                run["verified"] != COUNT * len(pages.LABELS) * (ROUNDS+3)):
            raise ValueError("Unexpected Node page fault schedule")
        for name, samples in run["samples"].items():
            if len(samples) != ROUNDS:
                raise ValueError("Missing phase measurement")
            for values in samples:
                if (len(values) != 6 or any(type(t) not in (float, int) or not isfinite(t) or t <= 0
                                            for t in values[:4]) or not isclose(sum(values[:3]), values[3]) or
                        any(type(n) is not int or n < 0 for n in values[4:])):
                    raise ValueError("Invalid phase measurement")
            all_samples[name].extend(samples)
    rows = [[k, *(round(median(column), 3) for column in zip(*v, strict=True))]
            for k, v in all_samples.items()]
    return [
        "### Node allocation diagnostic",
        "Medians for the original synchronous full-copy wrapper, in milliseconds. The last two "
        "columns count process-wide minor page faults before and during output allocation and copying. "
        "The median of the totals can differ from the sum of the medians.",
        table(["Instance", "Stage", "Wasm", "Output", "Total", "Before output", "During output"], rows),
        "Host flags include " + (", ".join(data["conditions"]["risks"]) or "none") + ".",
    ]


def tables(table, runtimes):
    runs = validate()
    flags = sorted({flag for run in runs for flag in run["conditions"]["risks"]})
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    peers, controls = [], []
    for mode in delivery.MODES:
        for engine, title in runtimes.items():
            groups = [run["engines"][engine]["samples"] for run in runs]
            pooled = {k: [t for group in groups for t in group[f"{mode} {k}"]] for k in delivery.NAMES}
            ms = {k: round(median(v), 3) for k, v in pooled.items()}
            fastest = min(EXTRA, key=ms.get)
            outcomes = ["lower" if ms[k] < ms[fastest] else "tied" if ms[k] == ms[fastest] else "higher"
                        for k in ("Kern", "Grouped")]
            peers.append([mode, title, ms["Kern"], ms["Grouped"], *(ms[k] for k in EXTRA), *outcomes])
            controls.append([mode, title, *(round(median(g[f"{mode} {key}"]), 3)
                                            for g in groups for key in ("Kern", "Grouped")),
                             paired(pooled, "Grouped", "Kern")])
    return [
        "## Worker round trips",
        f"{versions}. Median milliseconds for {COUNT:,} i64 readings, including worker messaging. "
        "Lower is faster. Copy keeps the original input. Move transfers it. The last columns compare "
        "each Kern median with the fastest peer at the displayed precision.",
        table(["Input", "Engine", "Default", "Grouped", *PEERS, "Default vs best", "Grouped vs best"], peers),
        "### Worker schedules",
        "Each schedule retains eleven rounds after three warmups. Counts give lower, equal and "
        "higher times for grouped versus default in all 22 matched rounds.",
        table(["Input", "Engine", "Forward default", "Forward grouped", "Reverse default",
               "Reverse grouped", "Grouped rounds"], controls),
        "Host flags include " + (", ".join(flags) or "none") + ".",
        *diagnostic(table, runs[0]),
    ]
