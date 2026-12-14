"""Audit the paired row schedules, including every tick-limited pilot sample."""
from statistics import median

from counter_memory import identity
from carry import BASE, HERE as CARRY
from events_report import check_runs, paired
from normalize_report import read
from prior_sdk import before_arrays
from rows import COPIES, COUNT, EVENT_COUNT, HERE, LABELS, MODES, NAMES, PEERS, WIDTHS, fingerprints


def validate(rebuilt):
    runs = [read(f"rows-{side}.json") for side in ("forward", "reverse")]
    pilot = [read(f"rows-pilot-{side}.json") for side in ("forward", "reverse")]
    modules = runs[0]["modules"]
    inputs = before_arrays(fingerprints())
    # The historical driver predates the compiler-optimized peer loops.
    inputs["bench/web/rows.js"] = "ac05e98a9cae63c24b1700d7e98c603c545971aa7f6901898eabdb0741052d78"
    check_runs(runs, LABELS, COUNT, runs[0], modules, inputs)
    inputs["bench/web/rows.py"] = "29d1705e34717178c3e026f616a30bc828b6fc1148415f27e7b48e561cb6320e"
    check_runs(pilot, LABELS, EVENT_COUNT, runs[0], modules, inputs, allow_zero=True)
    zeros = sorted((name, key) for run in pilot for name, engine in run["engines"].items()
                   for key, times in engine["samples"].items() for t in times if t == 0)
    if zeros != [("firefox", "i32 prepared C++"), ("firefox", "i32 prepared Zig")]:
        raise ValueError("Unexpected pilot clock resolution")
    if modules.keys() != WIDTHS.keys():
        raise ValueError("Missing batch width")
    scalar = read("balance-forward.json")["modules"]
    for width, names in modules.items():
        if tuple(names) != NAMES or names["C"] != names["C++"]:
            raise ValueError("Unexpected batch comparison modules")
        for key, row in names.items():
            expected = {k: scalar[width][key][k] for k in ("bytes", "sha256")}
            if row["scalar"] != expected:
                raise ValueError(f"Changed scalar source build for {key} {width}")
            if any(type(row[k]) is not int or row[k] < 1
                   for k in ("bytes", "functions", "optimized", "no_inlining")):
                raise ValueError("Missing batch code measurements")
            path = CARRY / width / f"{BASE}.wasm" if key == "Kern" else HERE / width / (key + ".wasm")
            if rebuilt and identity(path.read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError(f"Unmatched {width} batch module for {key}")
    # The carry comparison checks both old modules against the reference here.
    return runs


def tables(table, runtimes, rebuilt=False):
    runs = validate(rebuilt)
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    flags = sorted({flag for run in runs for flag in run["conditions"]["risks"]})
    results, controls = [], []
    for width in WIDTHS:
        for mode in MODES:
            for engine, title in runtimes.items():
                samples = [run["engines"][engine]["samples"] for run in runs]
                pooled = {k: [x for group in samples for x in group[f"{width} {mode} {k}"]] for k in COPIES}
                pooled["scalar"] = [x for group in samples for x in group[width + " scalar"]]
                ms = {k: round(median(v), 3) for k, v in pooled.items()}
                best = min(ms[k] for k in PEERS)
                outcomes = ["lower" if ms[k] < best else "tied" if ms[k] == best else "higher"
                            for k in ("Kern", "Kern B")]
                results.append([width, mode, title, *(ms[k] for k in COPIES), *outcomes])
                if mode == "copy":
                    controls.append([width, title, ms["scalar"], ms["Kern"], ms["Kern B"],
                                     paired(pooled, "Kern", "scalar"), paired(pooled, "Kern B", "scalar")])
    return [
        "## Named batch results",
        f"These runs used the SDK at `{BASE}`. The new [batch comparison](#private-scalars-across-rows) retains both binaries.",
        f"Median milliseconds for {COUNT:,} rows on {versions}. Prepared times start with resident input. "
        "Copy includes both input transfer and a fresh output array. A and B use the same Kern bytes. "
        "The last columns compare each against the lowest peer median at the displayed precision.",
        table(["Width", "Mode", "Engine", "Kern A", *PEERS, "Kern B", "A vs best", "B vs best"], results),
        "### One call per event or one call per array",
        "Both paths take a typed array and return an independent result. The scalar path uses the same "
        "Kern module as A. Counts give faster, equal and slower batch calls across 22 matched rounds.",
        table(["Width", "Engine", "Scalar ms", "Copy A ms", "Copy B ms", "A paired", "B paired"], controls),
        f"Host flags include {', '.join(flags) or 'none'}. The independent acceptance test was not run.",
    ]
