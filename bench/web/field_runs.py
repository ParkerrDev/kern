"""Time shuffled pairs of JavaScript and Wasm callers on the same input."""
import json
import os
from pathlib import Path
from statistics import median
import sys

from bench import measure
from build import SRC, run
from counter_memory import identity
from records import ENGINES, ROWS

ORDERS = ("normal", "reversed")
PROBES = ("dynamic", "mixed")
ROUNDS = 7


def sources():
    return {f:identity((SRC / f).read_bytes()) for f in (
        "short_counts.py", "test_short_counts.mjs", "field_runs.py",
        "records.py", "records.js", "records.wat", "bench.py", "counter_memory.py")}


def script(folder):
    path = folder / "fields.js"
    text = (SRC / "records.js").read_text()
    # Reuse the original callers. Extend the oracle for 128..255 and
    # record actual instantiation order independently of the draw order.
    for old, new in (
        ("Uint32Array(16 * 128 * 256)", "Uint32Array(16 * 256 * 256)"),
        ("n<128", "n<256"), ("key*2048", "key*4096"),
        ("mode === 'mixed' ? 127 : 0", "mode === 'dynamic' ? 0 : 127"),
        ("mode === 'mixed' ? 0 : 64", "mode === 'middle' ? 128 : mode === 'mixed' ? 0 : 64"),
        ("mask ? Math.floor(i/16)%128 : 64", "width + (mask ? Math.floor(i/16)%128 : 0)"),
        ("checks, stream, results}", "checks, creation:Object.keys(drivers), results}")):
        if old not in text:
            raise ValueError(f"Missing {old} in the record driver")
        text = text.replace(old, new)
    path.write_text(text)
    return path.resolve()


def study(cpu, folder, mode, files, specs, *, rounds=ROUNDS, fingerprints=sources):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = folder / f"{mode}.host.json"
    results = {}
    js = script(folder)
    available = os.sched_getaffinity(0)
    try:
        with Capture(log, exclude=[cpu]) as session:
            os.sched_setaffinity(0, [cpu])
            for tick, side in enumerate(ORDERS):
                results[side] = {}
                order = list(files)[::-1] if tick else list(files)
                modules = {n+" variable":files[n] for n in order}
                payload = dict(modules=modules, programs={}, previous="Prior", modes=[mode],
                               rounds=rounds, rows=ROWS)
                for j, engine in enumerate(ENGINES[::-1] if tick else ENGINES):
                    with session.trial("web", mode, tick*len(ENGINES)+j):
                        data = measure(engine, payload, js)
                        if data["creation"] != list(modules):
                            raise ValueError(f"Unexpected {engine} creation order")
                        results[side][engine] = data
                        samples = data["results"][mode]["samples"]
                        values = [round(median(samples[n+" variable/wasm"]), 3) for n in files]
                        print(mode, side, engine, *values, flush=True)
    finally:
        os.sched_setaffinity(0, available)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    tools = {t:run(t, "--version") for t in ("wasm2wat", "wat2wasm")}
    data = dict(modules=specs, affinity=[cpu], conditions=conditions, engines=results,
                sources=fingerprints(), script=identity(js.read_bytes()), tools=tools)
    (folder / (mode+".json")).write_text(json.dumps(data, separators=(",", ":"))+"\n")
