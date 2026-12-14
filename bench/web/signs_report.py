"""Validate every comparison, including the two old and new instances."""
from statistics import median

from counter_memory import identity
from events_report import check_runs, check_sdk, paired
from normalize_report import read
from signs import BASE, COUNT, MODES, PEERS, RESULT, SIGNED, WIDTHS, fingerprints, schedule


def validate(runs, rebuilt, base):
    programs, _, labels = schedule(base)
    files = fingerprints()
    if base == BASE:
        # The first schedules predate selection of the baseline by archive hash.
        files["bench/web/signs.py"] = "ee2576c9815009f5b69245a13272d1923866094918fd31af07c46845a61f3614"
        files["bench/web/signs.js"] = "c79e9001432e0430a12bce4fcf9e36ba98dd56979ed1c9272066971c62302c73"
    modules = runs[0]["modules"]
    check_runs(runs, labels, COUNT, runs[0], modules, files)
    if modules.keys() != WIDTHS.keys():
        raise ValueError("Missing arithmetic widths")
    for width, (directory, member) in WIDTHS.items():
        records = modules[width]
        if tuple(records) != (*programs, "loop"):
            raise ValueError("Missing rolling sum modules or driver")
        if base == BASE:
            newer = read("leaf-forward.json")["modules"][width]
            if records["Kern"] != newer[SIGNED] or records["loop"] != newer["loop"]:
                raise ValueError(f"Changed {width} comparison baseline or caller")
        else:
            check_sdk(records["Kern"], member)
        reference = read("numbers-forward.json" if width == "i32" else "events-forward.json")
        for key in PEERS:
            if records[key] != reference["modules"][key]:
                raise ValueError(f"Changed {key} peer at {width}")
        if not rebuilt:
            continue
        for key, row in records.items():
            if base == BASE and key == "Kern":
                key = SIGNED
            path = RESULT / f"loop-{width}.wasm" if key == "loop" else directory / f"{key}.wasm"
            if identity(path.read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError(f"Changed {width} arithmetic build for {key}")


def tables(table, runtimes, rebuilt=False):
    return (study(table, runtimes, rebuilt, SIGNED, "leaf") +
            study(table, runtimes, rebuilt, BASE, "signs"))


def study(table, runtimes, rebuilt, base, name):
    programs, copies, _ = schedule(base)
    direct = base == SIGNED
    runs = [read(f"{name}-{side}.json") for side in ("forward", "reverse")]
    validate(runs, rebuilt, base)
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    flags = sorted({flag for r in runs for flag in r["conditions"]["risks"]})
    results, checks, sizes = [], [], []
    for width in WIDTHS:
        for mode in MODES:
            for engine, title in runtimes.items():
                draws = [r["engines"][engine]["samples"] for r in runs]
                prefix = f"{width} {mode} "
                pooled = {k: draws[0][prefix+k] + draws[1][prefix+k] for k in copies}
                times = {k: round(median(v), 3) for k, v in pooled.items()}
                best = min(times[k] for k in PEERS)
                outcome = "lower" if times["Kern"] < best else "higher" if times["Kern"] > best else "tied"
                row = [width, mode, title]
                results.append([*row, *(times[k] for k in programs), outcome])
                checks.append([*row, times["Kern"], times["Kern B"], times[base], times["Old B"],
                               paired(pooled, "Kern", base), paired(pooled, "Kern B", "Old B")])
        for key in programs:
            row = runs[0]["modules"][width][key]
            sizes.append([width, key, *(row[k] for k in ("bytes", "functions", "optimized", "no_inlining"))])
    return [
        "## Direct task entries" if direct else "## Signed overflow comparisons",
        "Kern uses the SDK in this checkout." if direct else f"Kern uses the SDK at `{SIGNED}`.",
        f"Median milliseconds for {COUNT:,} events on {versions}. The shared loop calls each export "
        "from one JavaScript call site per width. Fixed uses a dedicated wrapper per target. The Wasm loop "
        "imports the same export and runs one call per event inside WebAssembly. Lower times are better.",
        table(["Width", "Caller", "Engine", *programs, "Kern vs fastest peer"], results),
        "### Direct entry controls" if direct else "### Same binary controls",
        "The A and B instances for each build use identical bytes. The main table uses A. Each median pools "
        "all 22 retained samples across both schedules. Counts show the current build faster, tied and slower "
        "in matched rounds against the previous build, separately for A and B.",
        table(["Width", "Caller", "Engine", "New A", "New B", "Old A", "Old B", "A paired", "B paired"], checks),
        f"Host flags include {', '.join(flags) or 'none'}. The independent acceptance test was not run.",
        "### Direct entry code size" if direct else "### Code size for the paired builds",
        "Instruction counts in bytes include all defined functions compiled by V8 on this host. "
        "The separate loop modules are excluded.",
        table(["Width", "Program", "Wasm bytes", "Functions", "Optimized bytes", "Without inlining"], sizes),
    ]
