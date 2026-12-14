"""Check all source-loop and common-loop comparisons against the published SDK."""
from math import isclose, isfinite
import re
from statistics import median

from carry import BASE, COPIES, COUNT, EXTRA, HERE, LABELS, MODES, NAMES, PEERS, WIDTHS, fingerprints
from counter_memory import identity
from events_report import check_runs, check_sdk, paired, schedule
from events import ROUNDS
import carry_copy
from prior_sdk import before_arrays
from normalize_report import check_host, read
import rows


def validate(rebuilt):
    runs = [read(f"carry-{side}.json") for side in ("forward", "reverse")]
    modules = runs[0]["modules"]
    check_runs(runs, LABELS, COUNT, runs[0], modules, before_arrays(fingerprints()))
    if modules.keys() != WIDTHS.keys():
        raise ValueError("Missing scalar caching width")
    previous = read("rows-forward.json")["modules"]
    for width, records in modules.items():
        if tuple(records) != NAMES or records["C loop"] != records["C++ loop"]:
            raise ValueError("Unexpected private scalar comparison builds")
        if records["Kern"]["scalar"] != previous[width]["Kern"]["scalar"]:
            raise ValueError("Changed single-call API")
        for key, row in records.items():
            if (not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or
                    any(type(row[k]) is not int or row[k] < 1
                        for k in ("bytes", "functions", "optimized", "no_inlining"))):
                raise ValueError(f"Invalid batch measurements for {key}")
            if key in PEERS and row != previous[width][key]:
                raise ValueError("Changed peer with the common Wasm caller")
            if key == BASE and row != {k: v for k, v in previous[width]["Kern"].items() if k != "scalar"}:
                raise ValueError("Changed prior batch compiler output")
            directory = rows.HERE if key in rows.NAMES else HERE
            path = directory / width / (key + ".wasm")
            if rebuilt and identity(path.read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError(f"Rebuild differs for {width} {key}")
    check_sdk(modules["i32"]["Kern"], "rolling-batch.wasm")
    return runs


def phases(table, reference):
    data = read("carry-copy.json")
    check_host(data, False, ("node",))
    labels = carry_copy.LABELS
    records = reference["modules"]["i64"]
    modules = {name: {k: records[name][k] for k in ("bytes", "sha256")} for name in labels[:2]}
    runs = data["engines"]["node"]
    if (data["sources"] != carry_copy.sources() or data["modules"] != modules or len(runs) != 2 or
            data["affinity"] != reference["affinity"]):
        raise ValueError("Mismatched copy diagnostic")
    times = {k: [] for k in labels}
    for side, run in enumerate(runs):
        if (run["version"] != reference["engines"]["node"]["version"] or run["count"] != COUNT or
                run["order"] != schedule(side, labels) or list(run["samples"]) != labels or
                run["verified"] != COUNT * len(labels) * (ROUNDS + 3)):
            raise ValueError("Unexpected copy schedule")
        for key, samples in run["samples"].items():
            if len(samples) != ROUNDS:
                raise ValueError("Missing copy sample")
            for values in samples:
                if (len(values) != 4 or not all(isfinite(x) and x > 0 for x in values)
                        or not isclose(sum(values[:3]), values[3])):
                    raise ValueError("Invalid copy sample")
            times[key].extend(samples)
    rows = [[key, *(round(median(part), 3) for part in zip(*samples, strict=True))]
            for key, samples in times.items()]
    return [
        "### Node i64 copy diagnostic",
        "A separate run timed each phase of a 32 MiB copy with only the two Kern builds loaded. "
        "Each median uses 22 retained trials across two processes. The median of the totals can "
        "differ from the sum of the phase medians. All times are in milliseconds.",
        table(["Instance", "Input copy", "Wasm", "Allocate and copy output", "Total"], rows),
        "Host flags include " + (", ".join(data["conditions"]["risks"]) or "none") + ".",
    ]


def tables(table, runtimes, rebuilt=False):
    runs = validate(rebuilt)
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    flags = sorted({flag for r in runs for flag in r["conditions"]["risks"]})
    controls, shared, source, sizes = [], [], [], []
    for width in WIDTHS:
        for mode in MODES:
            for engine, title in runtimes.items():
                groups = [run["engines"][engine]["samples"] for run in runs]
                pooled = {k: [x for group in groups for x in group[f"{width} {mode} {k}"]] for k in COPIES}
                ms = {k: round(median(v), 3) for k, v in pooled.items()}
                best = min(ms[k] for k in (*PEERS, *EXTRA))
                outcomes = ["lower" if ms[k] < best else "tied" if ms[k] == best else "higher"
                            for k in ("Kern", "Kern B")]
                row = [width, mode, title]
                controls.append([*row, ms["Kern"], ms[BASE], paired(pooled, "Kern", BASE),
                                 ms["Kern B"], ms["Old B"], paired(pooled, "Kern B", "Old B")])
                source.append([*row, ms["Kern"], *(ms[k] for k in EXTRA), ms["Kern B"], *outcomes])
                shared.append([*row, ms["Kern"], *(ms[k] for k in PEERS), ms["Kern B"]])
        for key in ("Kern", BASE, *EXTRA):
            r = runs[0]["modules"][width][key]
            sizes.append([width, key, *(r[k] for k in ("bytes", "functions", "optimized", "no_inlining"))])
    return [
        "## Private scalars across rows",
        f"Median milliseconds for {COUNT:,} readings on {versions}. A and B use independent instances. "
        "The peers here compiled their loops from source. The last two columns compare each Kern median "
        "against the lowest peer time across both loop styles at the displayed precision.",
        table(["Width", "Mode", "Engine", "Kern A", *PEERS, "Kern B", "A vs best", "B vs best"], source),
        "### Matched batch builds",
        f"Old uses the same source compiled at `{BASE}`. Counts give the number of matched rounds with "
        "lower, equal and higher times on the new build. Both schedules contribute eleven rounds.",
        table(["Width", "Mode", "Engine", "A", "Old A", "A paired", "B", "Old B", "B paired"], controls),
        f"Host flags include {', '.join(flags) or 'none'}. The independent acceptance test was not run.",
        "### Peers with the common Wasm loop",
        "Same schedules and units. Each peer uses the same scalar module and appended loop as the "
        "[previous comparison](#named-batch-results).",
        table(["Width", "Mode", "Engine", "Kern A", *PEERS, "Kern B"], shared),
        *phases(table, runs[0]),
        "### Batch code size",
        "V8 instruction bytes include every defined function. Kern exports three maps. Each source peer "
        "exports one. The original common-loop measurements are in the raw schedules.",
        table(["Width", "Program", "Wasm bytes", "Functions", "Optimized bytes", "Without inlining"], sizes),
    ]
