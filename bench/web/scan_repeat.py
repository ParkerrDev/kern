"""Retest the compiled drivers without changing the first run or recompiling."""
import argparse
import json
import os

from scan_compare import first, sources
from scan_probes import HERE, encoded, identity, study


def replay(cpu):
    original = HERE / "final"
    data = json.loads((original / "builds.json").read_text())
    run = json.loads((original / "runs.json").read_text())
    if run["modules"] != data["modules"] or run["sources"] != data["sources"] or data["sources"] != sources():
        raise ValueError("Rebuild and run the comparison before repeating")
    folder = HERE / "repeat"
    folder.mkdir(exist_ok=True)
    files = {}
    for name, spec in data["modules"].items():
        raw = (HERE / (name+".driver.wasm")).read_bytes()
        if identity(raw) != spec["driver"]:
            raise ValueError(f"Changed driver {name}")
        files[name] = encoded(raw)
    print(*files, flush=True)
    study(cpu, folder, files, data["modules"], rounds=first.ROUNDS, modes=first.MODES, fingerprint=sources)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int, required=True)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available CPU")
    replay(args.cpu)
