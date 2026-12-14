"""Compare two compiler revisions with the same input allocation and timed calls."""
import argparse
import json
import platform
from pathlib import Path
from statistics import median

from bench import measure
from build import OUT, SRC, run
from count import DIR, encoded
from counter_memory import identity, prepare, sources

PREVIOUS = "9a71f46"
ARCHIVE = SRC / "history" / PREVIOUS
LABEL = "Kern SIMD"
RUNTIMES = ("node", "chromium", "firefox", "webkit")


def previous_driver():
    DIR.mkdir(exist_ok=True, parents=True)
    path = DIR / f"{PREVIOUS}.driver.wasm"
    run("wat2wasm", ARCHIVE / "count.wat", "-o", path)
    old = json.loads((ARCHIVE / "count.json").read_text())
    if identity(path.read_bytes())["sha256"] != old["modules"][LABEL]["sha256"]:
        raise ValueError("Failed to reproduce previous checked counter")
    return path


def study(engines, rounds):
    paths = {PREVIOUS: previous_driver(), "Kern": DIR / f"{LABEL}.driver.wasm"}
    peers, drivers = {}, {}
    for label, path in paths.items():
        raw, drivers[label] = prepare(path)
        peers[label] = dict(driver=encoded(raw), original=encoded(path.read_bytes()), export="count")
    observations = {}
    for i, engine in enumerate(engines):
        observations[engine] = {}
        for occupied in ((0,8) if i % 2 == 0 else (8,0)):
            for vary in (False, True):
                args = dict(peers=peers, rounds=rounds, vary=vary, layout="common", occupied=occupied)
                trial = measure(engine, args, "count.js")
                key = f"{occupied}-" + ("rotating" if vary else "fixed")
                observations[engine][key] = trial
                print(engine, key, {s: [round(median(r[label]),3) for label in paths]
                                     for s,r in trial["samples"].items()}, flush=True)
    return dict(drivers=drivers, system=platform.system(), machine=platform.machine(), sources=sources(),
                runner=identity(Path(__file__).read_bytes()), engines=observations)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=OUT / "count-pair.json")
    cli.add_argument("--engines", nargs="+", choices=RUNTIMES, default=list(RUNTIMES))
    cli.add_argument("--rounds", type=int, default=15)
    args = cli.parse_args()
    if not 1 <= args.rounds <= 1000:
        cli.error("Supply 1 to 1000 rounds")
    args.output.write_text(json.dumps(study(args.engines, args.rounds), indent=2) + "\n")
