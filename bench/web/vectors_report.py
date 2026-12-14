"""Validate the published vector-length measurements and their shipped modules."""
import re
from statistics import median

from counter_memory import identity
from events_report import check_runs, check_sdk, paired
from normalize_report import read
from vectors import COUNT, HERE, LABELS, NAMES, PEERS, WIDTHS, fingerprints


def validate(rebuilt):
    runs = [read(f"vectors-{side}.json") for side in ("forward", "reverse")]
    modules = runs[0]["modules"]
    if tuple(modules) != NAMES:
        raise ValueError("Unexpected vector builds")
    files = fingerprints()
    # These schedules predate the addition of the packed renderer to the SDK.
    files["bench/web/footprint.py"] = "13b3415e1a953219dd493ca5ef990f30d900a7a94c000c5ec738bf17e1317a13"
    check_runs(runs, LABELS, COUNT, runs[0], modules, files)
    for suffix in ("", " SIMD"):
        if modules["C"+suffix] != modules["C++"+suffix]:
            raise ValueError("Expected identical C and C++ controls")
        check_sdk(modules["Kern"+suffix], "vectors-batch" + ("-simd" if suffix else "") + ".wasm")
    for name, row in modules.items():
        if not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or any(
                type(row[k]) is not int or row[k] < 1 for k in ("bytes", "functions", "optimized", "no_inlining")):
            raise ValueError(f"Invalid vector build identity for {name}")
        if rebuilt and identity((HERE / f"{name}.wasm").read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Rebuilt vector module differs for {name}")
    return runs


def tables(table, runtimes, rebuilt):
    runs = validate(rebuilt)
    versions = ", ".join(title+" "+runs[0]["engines"][key]["version"] for key, title in runtimes.items())
    flags = sorted({risk for run in runs for risk in run["conditions"]["risks"]})
    results, comparisons = [], []
    for width in WIDTHS:
        for key, title in runtimes.items():
            samples = {name: [t for run in runs for t in run["engines"][key]["samples"][f"f{width} {name}"]]
                       for name in NAMES}
            ms = {name: round(median(values), 3) for name, values in samples.items()}
            for mode, suffix in (("Scalar", ""), ("SIMD", " SIMD")):
                results.append([f"f{width}", title, mode, *(ms[name+suffix] for name in ("Kern", *PEERS))])
            comparisons.append([f"f{width}", title, ms["Guarded"], ms["Kern"], ms["Kern SIMD"],
                                paired(samples, "Kern", "Guarded"), paired(samples, "Kern SIMD", "Kern")])
    sizes = [[name, r["bytes"], r["functions"], r["optimized"], r["no_inlining"]]
             for name, r in runs[0]["modules"].items()]
    return [
        "## Packed vector lengths",
        f"Median milliseconds for {COUNT:,} resident pairs per call, lower is faster. "
        f"Engines were {versions}. Each cell includes 11 samples in each order after three warmups. "
        "Input staging and checking every output bit are outside the timer.",
        table(["Width", "Engine", "Loop", "Kern", *PEERS], results),
        "### Direct and guarded calls",
        "The guarded control calls both procedures during initialization to preserve their internal word "
        "signatures. All timed calls use the same floating-point batch interface. The final columns count "
        "faster, equal and slower rounds in matched order.",
        table(["Width", "Engine", "Guarded", "Direct", "SIMD", "Direct vs guarded", "SIMD vs direct"], comparisons),
        "### Vector module sizes",
        "Each module contains both widths. Kern also exports the scalar procedures and keeps a private "
        "task memory. V8 counts cover optimized instructions for the whole module.",
        table(["Build", "Wasm bytes", "Functions", "V8 bytes", "No inlining"], sizes),
        f"Host flags include {', '.join(flags) or 'none'}. These observations lack independent acceptance.",
    ]
