"""Validate every comparison, including the two old and new instances."""
from statistics import median

from counter_memory import identity
from events_report import check_runs, check_sdk, paired
from normalize_report import read
from signs import BASE, COPIES, LABELS, MODES, PEERS, PROGRAMS, RESULT, WIDTHS, COUNT, fingerprints


def validate(runs, rebuilt):
    modules = runs[0]["modules"]
    check_runs(runs, LABELS, COUNT, runs[0], modules, fingerprints())
    if modules.keys() != WIDTHS.keys():
        raise ValueError("Missing arithmetic widths")
    for width, (directory, member) in WIDTHS.items():
        records = modules[width]
        if tuple(records) != (*PROGRAMS, "loop"):
            raise ValueError("Missing rolling sum modules or driver")
        check_sdk(records["Kern"], member)
        reference = read("numbers-forward.json" if width == "i32" else "events-forward.json")
        for key in PEERS:
            if records[key] != reference["modules"][key]:
                raise ValueError(f"Changed {key} peer at {width}")
        if not rebuilt:
            continue
        for key, row in records.items():
            path = RESULT / f"loop-{width}.wasm" if key == "loop" else directory / f"{key}.wasm"
            if identity(path.read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError(f"Changed {width} arithmetic build for {key}")


def tables(table, runtimes, rebuilt=False):
    runs = [read(f"signs-{side}.json") for side in ("forward", "reverse")]
    validate(runs, rebuilt)
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    flags = sorted({flag for r in runs for flag in r["conditions"]["risks"]})
    results, checks, sizes = [], [], []
    for width in WIDTHS:
        for mode in MODES:
            for engine, title in runtimes.items():
                draws = [r["engines"][engine]["samples"] for r in runs]
                prefix = f"{width} {mode} "
                pooled = {k: draws[0][prefix+k] + draws[1][prefix+k] for k in COPIES}
                times = {k: round(median(v), 3) for k, v in pooled.items()}
                best = min(times[k] for k in PEERS)
                outcome = "lower" if times["Kern"] < best else "higher" if times["Kern"] > best else "tied"
                row = [width, mode, title]
                results.append([*row, *(times[k] for k in PROGRAMS), outcome])
                checks.append([*row, times["Kern"], times["Kern B"], times[BASE], times["Old B"],
                               paired(pooled, "Kern", BASE), paired(pooled, "Kern B", "Old B")])
        for key in PROGRAMS:
            row = runs[0]["modules"][width][key]
            sizes.append([width, key, *(row[k] for k in ("bytes", "functions", "optimized", "no_inlining"))])
    return [
        "## Signed overflow comparisons",
        f"Median milliseconds for {COUNT:,} events on {versions}. The shared loop calls each export "
        "from one JavaScript call site per width. Fixed uses a dedicated wrapper per target. The Wasm loop "
        "imports the same export and runs one call per event inside WebAssembly. Lower times are better.",
        table(["Width", "Caller", "Engine", *PROGRAMS, "Kern vs fastest peer"], results),
        "### Same binary controls",
        "The A and B instances for each build use identical bytes. The main table uses A. Each median pools "
        "all 22 retained samples across both schedules. Counts show the current build faster, tied and slower "
        "in matched rounds against the previous build, separately for A and B.",
        table(["Width", "Caller", "Engine", "New A", "New B", "Old A", "Old B", "A paired", "B paired"], checks),
        f"Host flags include {', '.join(flags) or 'none'}. The independent acceptance test was not run.",
        "### Code size for the paired builds",
        "Instruction counts in bytes include all defined functions compiled by V8 on this host. "
        "The separate loop modules are excluded.",
        table(["Width", "Program", "Wasm bytes", "Functions", "Optimized bytes", "Without inlining"], sizes),
    ]
