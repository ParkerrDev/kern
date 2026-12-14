"""Verify the SDK bindings, matched schedules and identical source loops."""
from statistics import median

from arrays import LABELS, MODES, fingerprints, selected
from carry import COUNT, EXTRA, PEERS, WIDTHS
from events_report import check_runs, paired
from normalize_report import read
from prior_sdk import before_library_workers


def validate():
    runs = [read(f"arrays-{side}.json") for side in ("forward", "reverse")]
    previous = read("carry-forward.json")
    # carry_report checks each of these modules against the rebuilt bytes.
    if runs[0]["versions"] != previous["versions"]:
        raise ValueError("Array comparison toolchain differs from the source loops")
    check_runs(runs, LABELS, COUNT, runs[0], selected(previous["modules"]), before_library_workers(fingerprints()))
    return runs


def tables(table, runtimes):
    runs = validate()
    flags = sorted({flag for run in runs for flag in run["conditions"]["risks"]})
    versions = ", ".join(f'{runtimes[k]} {v["version"]}' for k, v in runs[0]["engines"].items())
    controls, peers = [], []
    for mode in MODES:
        for width in WIDTHS:
            for engine, title in runtimes.items():
                groups = [run["engines"][engine]["samples"] for run in runs]
                samples = {key: [t for g in groups for t in g[f"{width} {mode} {key}"]]
                           for key in ("Kern", "Previous", "Kern B", *EXTRA)}
                ms = {key: round(median(times), 3) for key, times in samples.items()}
                row = [mode, width, title]
                best = min(ms[key] for key in EXTRA)
                outcomes = ["lower" if ms[k] < best else "tied" if ms[k] == best else "higher"
                            for k in ("Kern", "Kern B")]
                peers.append([*row, ms["Kern"], *(ms[key] for key in EXTRA), ms["Kern B"], *outcomes])
                controls.append([*row, ms["Previous"], ms["Kern"], paired(samples, "Kern", "Previous"),
                                 ms["Kern B"], paired(samples, "Kern B", "Previous")])
    labels = ["Output", "Width", "Engine"]
    return [
        "## Returning arrays",
        f"{versions}. Median milliseconds per 4,194,304 inputs. Lower is faster. "
        "A and B are separate instances of the same Kern module. The last two columns compare "
        "each median with the lowest peer median at the displayed precision.",
        table([*labels, "Kern A", *PEERS, "Kern B", "A vs best", "B vs best"], peers),
        "### Same Wasm with the previous SDK",
        "Previous uses the bindings at `abcddf3`. For fresh output it calls `map`. For reuse it "
        "copies through `prepareMap`. Counts give lower, equal and higher times relative to "
        "Previous in the 22 matched rounds.",
        table([*labels, "Previous", "Kern A", "A rounds", "Kern B", "B rounds"], controls),
        "Host flags include " + (", ".join(flags) or "none") + ".",
    ]
