"""Swap code between two fixed timing slots and compare identical copies."""
import argparse
import json
import platform
from pathlib import Path

from bench import measure
from build import OUT
from count import DIR, encoded
from count_pair import LABEL, PREVIOUS, previous_driver
from counter_memory import identity, prepare, sources

CASES = ((PREVIOUS, "Kern"), ("Kern", PREVIOUS), (PREVIOUS, PREVIOUS), ("Kern", "Kern"))
SLOTS = ("left", "right")


def study():
    paths = {PREVIOUS: previous_driver(), "Kern": DIR / f"{LABEL}.driver.wasm"}
    peers, drivers = {}, {}
    for label, path in paths.items():
        raw, drivers[label] = prepare(path)
        peers[label] = dict(driver=encoded(raw), original=encoded(path.read_bytes()), export="count")
    results = {}
    for i, engine in enumerate(("webkit", "firefox")):
        trials = results[engine] = []
        for a,b in CASES[i:] + CASES[:i]:
            pair = dict(left=peers[a], right=peers[b])
            record = dict(left=a, right=b)
            for vary in (False, True):
                key = "rotating" if vary else "fixed"
                args = dict(peers=pair, rounds=45, vary=vary, layout="common")
                record[key] = measure(engine, args, "count.js")
                if trials and record[key]["order"] != trials[0][key]["order"]:
                    raise ValueError("Swapping implementations changed slot order")
            trials.append(record)
            print(engine, a, b, flush=True)
    return dict(drivers=drivers, system=platform.system(), machine=platform.machine(), sources=sources(),
                runner=identity(Path(__file__).read_bytes()), engines=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=OUT / "count-control.json")
    args = cli.parse_args()
    args.output.write_text(json.dumps(study(), indent=2) + "\n")
