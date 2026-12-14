"""Hold the timed order and the code constant while changing the input allocation."""
import argparse
import json
import platform
from pathlib import Path
from statistics import median

from bench import measure
from build import OUT
from count import DIR, build_counters, encoded
from counter_memory import sources

LABELS = ("Kern SIMD", "C aligned")
LAYOUTS = {
    "separate": ("separate", False, 0),
    "reversed": ("separate", True, 0),
    "common": ("common", False, 0),
    "common-reversed": ("common", True, 0),
    "occupied": ("common", False, 8),
}
COPIES = {f"{name} {i}": name for i in range(8) for name in LABELS}


def groups(trial, size, name):
    order = trial["allocation"]["construction"]
    samples = trial["samples"][size]
    return [median(v for k in keys if COPIES[k] == name for v in samples[k])
            for keys in (order[:8], order[8:])]


def run(engines, rounds):
    versions, peers, modules, drivers = build_counters()
    instances = {}
    for label in LABELS:
        # Validate the private copy and its imported counterpart against the same histogram.
        private = encoded((DIR / f"{label}.driver.wasm").read_bytes())
        instances[label] = dict(driver=peers[label]["driver"], original=private, export="count")
    copies = {key: instances[label] for key, label in COPIES.items()}
    results = {}
    for idx, engine in enumerate(engines):
        trials = results[engine] = {}
        layouts = list(LAYOUTS.items())
        for name, (layout, reverse, occupied) in layouts[idx:] + layouts[:idx]:
            trial = measure(engine, dict(peers=copies, rounds=rounds, layout=layout,
                                         reverse=reverse, occupied=occupied), "count.js")
            if trials and trial["order"] != next(iter(trials.values()))["order"]:
                raise ValueError("Changing allocation changed timing order")
            trials[name] = trial
            print(engine, name, *(groups(trial,"1048576",label) for label in LABELS), flush=True)
    return dict(machine=platform.machine(), system=platform.system(), sources=sources(),
                versions=versions, copies=COPIES, engines=results,
                modules={k: modules[k] for k in LABELS}, drivers={k: drivers[k] for k in LABELS})


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", default=["node", "chromium", "firefox", "webkit"],
                     choices=["node", "chromium", "firefox", "webkit"])
    cli.add_argument("--rounds", type=int, default=15)
    cli.add_argument("--output", type=Path, default=OUT / "allocation.json")
    args = cli.parse_args()
    if not 1 <= args.rounds <= 1000:
        cli.error("Supply 1 to 1000 rounds")
    data = run(args.engines, args.rounds)
    args.output.write_text(json.dumps(data, indent=2) + "\n")
