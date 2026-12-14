"""Compare both instances of each task loop, including the older compiler."""
from statistics import median
import re

from carry import BASE, COUNT, EXTRA, MODES, PEERS, WIDTHS
from counter_memory import identity
from events_report import check_runs, paired
from normalize_report import read
from prior_sdk import before_library_workers
from unroll import COPIES, HERE, LABELS, fingerprints


def validate(rebuilt):
    runs = [read(f"unroll-{side}.json") for side in ("forward", "reverse")]
    previous = read("carry-forward.json")
    modules = runs[0]["modules"]
    check_runs(runs, LABELS, COUNT, runs[0], modules, before_library_workers(fingerprints()))
    if runs[0]["versions"] != previous["versions"] or modules.keys() != WIDTHS.keys():
        raise ValueError("Unexpected grouped build tools or widths")
    for width, records in modules.items():
        if {k: v for k, v in records.items() if k != "Grouped"} != previous["modules"][width]:
            raise ValueError("Unmatched peer or default build")
        group = records["Grouped"]
        if (not re.fullmatch("[a-f0-9]{64}", group["sha256"]) or
                group["functions"] != records["Kern"]["functions"] or
                group["bytes"] <= records["Kern"]["bytes"] or
                any(type(group[k]) is not int or group[k] < 1 for k in ("bytes", "optimized", "no_inlining"))):
            raise ValueError("Invalid grouped module metadata")
        path = HERE / width / "Grouped.wasm"
        if rebuilt and identity(path.read_bytes()) != {k: group[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Rebuilt grouped loop differs for {width}")
    return runs


def tables(table, runtimes, rebuilt):
    runs = validate(rebuilt)
    controls, peers, sizes = [], [], []
    flags = sorted({flag for run in runs for flag in run["conditions"]["risks"]})
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    for width in WIDTHS:
        for mode in MODES:
            for engine, title in runtimes.items():
                groups = [run["engines"][engine]["samples"] for run in runs]
                samples = {k: [x for g in groups for x in g[f"{width} {mode} {k}"]] for k in COPIES}
                ms = {k: round(median(times), 3) for k, times in samples.items()}
                row = [mode, width, title]
                best = [min(ms[p], ms[q]) for p, q in zip(PEERS, EXTRA, strict=True)]
                outcomes = ["lower" if ms[k] < min(best) else "tied" if ms[k] == min(best) else "higher"
                            for k in ("Grouped", "Grouped B")]
                peers.append([*row, ms["Grouped"], *best, ms["Grouped B"], *outcomes])
                controls.append([*row, ms["Kern"], ms["Grouped"], paired(samples, "Grouped", "Kern"),
                                 ms["Kern B"], ms["Grouped B"], paired(samples, "Grouped B", "Kern B"),
                                 ms[BASE], ms["Old B"]])
        for key in ("Kern", "Grouped"):
            record = runs[0]["modules"][width][key]
            sizes.append([width, key, *(record[k] for k in ("bytes", "optimized", "no_inlining"))])
    titles = ["Mode", "Width", "Engine"]
    return [
        "## Four rows per loop",
        f"Median milliseconds for {COUNT:,} readings on {versions}. Lower is faster. "
        "A and B are separate instances of the grouped build. Each peer column shows the lower "
        "median from its source loop and the common Wasm loop. Both appear in the raw samples. "
        "The last columns compare each grouped median with the best peer at the precision shown.",
        table([*titles, "A", *PEERS, "B", "A vs best", "B vs best"], peers),
        "### Matched loop timings",
        f"Default uses one row per loop. Old uses the compiler at `{BASE}`. Counts show how often "
        "the grouped build had lower, equal and higher times than the default in 22 matched rounds.",
        table([*titles, "Default A", "Grouped A", "A rounds", "Default B", "Grouped B", "B rounds",
               "Old A", "Old B"], controls),
        "Host flags include " + (", ".join(flags) or "none") + ".",
        "### Four-row code size",
        "The optimized and no-inlining columns sum native instruction bytes across all nine functions.",
        table(["Width", "Build", "Wasm bytes", "Optimized bytes", "Without inlining"], sizes),
    ]
