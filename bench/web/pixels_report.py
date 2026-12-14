"""Keep both frame timing windows, including identical-code controls."""
import re
from statistics import median

from counter_memory import identity
from events_report import check_runs, check_sdk, paired
from normalize_report import read
from pixels import BASE, HEIGHT, HERE, LABELS, LONG, NAMES, PASSES, PEERS, WIDTH, fingerprints


def validate(rebuilt):
    studies = {}
    for prefix, size in (("", PASSES), ("long-", LONG)):
        runs = [read(f"pixels-{prefix}{side}.json") for side in ("forward", "reverse")]
        files = fingerprints()
        if not prefix:
            # The short run preceded the addition of the --long option.
            files["bench/web/pixels.py"] = "dfa790c0996bace700b94b4ae0e9d814f0c5a3105a50af13ae15e82b2dc2540c"
        reference = studies.get(PASSES, runs)[0]
        modules = reference["modules"]
        check_runs(runs, LABELS, WIDTH*HEIGHT, reference, modules, files)
        for run in runs:
            for engine in run["engines"].values():
                if (engine["width"], engine["height"], engine["passes"]) != (WIDTH, HEIGHT, size):
                    raise ValueError("Unexpected frame geometry or timing window")
        studies[size] = runs
    if tuple(modules) != NAMES or modules["C"] != modules["C++"]:
        raise ValueError("Unexpected frame modules or unequal controls")
    check_sdk(modules["Kern SIMD"], "ripples-simd.wasm")
    check_sdk(modules["Kern scalar"], "ripples.wasm")
    for name, row in modules.items():
        if not re.fullmatch("[a-f0-9]{64}", row["sha256"]) or any(
                type(row[k]) is not int or row[k] < 1 for k in ("bytes", "functions", "optimized", "no_inlining")):
            raise ValueError(f"Invalid frame build identity for {name}")
        if rebuilt and identity((HERE / f"{name}.wasm").read_bytes()) != {k: row[k] for k in ("bytes", "sha256")}:
            raise ValueError(f"Rebuilt frame module differs for {name}")
    return studies


def tables(table, runtimes, rebuilt):
    studies = validate(rebuilt)
    reference = studies[PASSES][0]
    versions = ", ".join(title+" "+reference["engines"][key]["version"] for key, title in runtimes.items())
    flags = sorted({risk for runs in studies.values() for run in runs for risk in run["conditions"]["risks"]})
    rows, comparisons = [], []
    for passes, runs in studies.items():
        for key, title in runtimes.items():
            samples = {name: [t for run in runs for t in run["engines"][key]["samples"][name]] for name in LABELS}
            ms = {name: median(values) / passes for name, values in samples.items()}
            best = min(ms[name] for name in PEERS)
            result = "lower" if ms["Kern SIMD"] < best else "higher" if ms["Kern SIMD"] > best else "tied"
            rows.append([title, passes, *(f"{ms[name]:.3f}" for name in LABELS), result])
            comparisons.append([title, passes, *(paired(samples, "Kern SIMD", name)
                                                  for name in ("Kern scalar", BASE, *PEERS, "Kern copy"))])
    sizes = [[name, r["bytes"], r["functions"], r["optimized"], r["no_inlining"]]
             for name, r in reference["modules"].items()]
    return [
        "## Packed pixel results",
        f"Median milliseconds per {WIDTH} × {HEIGHT} frame on {versions}. Lower is faster. "
        "Each window pools 11 blocks from each order after three warmups per order. The last column compares "
        "unrounded medians. The copy uses identical Kern bytes in a separate instance. C and C++ also match byte for byte.",
        table(["Engine", "Frames per block", *LABELS, "Kern SIMD vs fastest peer"], rows),
        "### Paired frame blocks",
        "Counts of blocks where Kern SIMD took less, equal or more time than each comparison in the same round. "
        "A tied time can reflect timer resolution.",
        table(["Engine", "Frames per block", "Kern scalar", BASE, *PEERS, "Kern copy"], comparisons),
        "### Frame code sizes",
        "V8 bytes cover every optimized function in the module. Kern exports main, map and render. "
        "Peer modules only expose the frame entry and memory.",
        table(["Build", "Wasm bytes", "Functions", "V8 bytes", "No inlining"], sizes),
        f"Host flags include {', '.join(flags) or 'none'}. These observations lack independent acceptance.",
    ]
