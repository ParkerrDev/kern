"""Repeat the changed code side by side in the same engines, with the standard oracles."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

from bench import measure
from build import OUT, SRC, isolate, run
from count_pair import previous_driver

HISTORY = SRC / "history/0f89b78"
STUDY = OUT / "paired"
TASKS = {"clamp": 1, "remainder": 1, "ripples": 5}
BEFORE = "0f89b78"


def previous(task, expected):
    path = STUDY / f"{task}.wasm"
    run("wat2wasm", HISTORY / f"{task}.wat", "-o", path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Archived {task} no longer reproduces the recorded binary")
    return path


def prepare():
    STUDY.mkdir(exist_ok=True, parents=True)
    old = json.loads((HISTORY / "samples.json").read_text())["engines"]["node"]["samples"]
    fresh = json.loads((OUT / "modules.json").read_text())["tasks"]
    tasks = {}
    for name, arity in TASKS.items():
        path = previous(name, old[name]["Kern"]["sha256"])
        peer = isolate(path, "main", arity, STUDY / f"{name}.driver.wasm")
        tasks[name] = {BEFORE: peer, "Kern": fresh[name]["Kern"]}
    count = json.loads((HISTORY / "count.json").read_text())["modules"]["Kern SIMD"]
    # Preserve the original comparison. The next counter revision has
    # its own matched trials in count_pair.py with common input memory.
    drivers = {BEFORE: previous("count", count["sha256"]), "Kern": previous_driver()}
    peers, modules = {}, {}
    for name, path in drivers.items():
        raw = path.read_bytes()
        text = base64.b64encode(raw).decode()
        peers[name] = dict(driver=text, original=text, export="count")
        modules[name] = dict(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    return tasks, peers, modules


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", choices=["node", "chromium", "firefox", "webkit"],
                     default=["node"])
    cli.add_argument("--output", type=Path, default=OUT / "paired.json")
    args = cli.parse_args()
    tasks, peers, modules = prepare()
    results = {}
    for engine in args.engines:
        scalar = measure(engine, dict(tasks=tasks, rounds=15, passes=768))
        count = measure(engine, dict(peers=peers, rounds=15, vary=True), "count.js")
        results[engine] = dict(scalar=scalar, count=count)
    args.output.write_text(json.dumps(dict(modules=modules, engines=results), indent=2) + "\n")


if __name__ == "__main__":
    main()
