"""Time frame computation, 2D drawing and a final readback per block."""
import argparse
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys

from build import OUT, SRC
from counter_memory import identity
from events import ROUNDS, SDK
from pixels import LOOPS, PEERS, WIDTH, HEIGHT, build

HERE = OUT / "canvas"
NAMES = ("Kern SIMD", *PEERS)
LABELS = (*NAMES, "Kern fresh", "Kern copy", "Worker bytes", "Worker bitmap")
BINDINGS = ("kern.mjs", "worker.mjs")
ENGINES = ("chromium", "firefox", "webkit")
PASSES = 32


def sources():
    paths = [SDK / name for name in BINDINGS] + [SRC / "canvas.py", SRC / "canvas.mjs"]
    return {str(path): identity(path.read_bytes())["sha256"] for path in paths}


def prepare():
    # Rebuild the six four-vector modules. A different build needs a new report.
    artifacts, _, payload = build(loops=True)
    previous = json.loads((SRC / "loops-scene-forward.json").read_bytes())["modules"]
    modules = {name: artifacts[name] for name in NAMES}
    if modules != {name: previous[name] for name in NAMES}:
        raise ValueError("Different four-vector modules")
    if (LOOPS / "Kern SIMD.wasm").read_bytes() != (SDK / "ripples-simd.wasm").read_bytes():
        raise ValueError("Renderer differs from SDK")
    HERE.mkdir(exist_ok=True)
    return modules, {name: payload["files"][name] for name in NAMES}, payload["rust"]["Rust"]


def measure(engine, args):
    from playwright.sync_api import sync_playwright
    origin = "https://kern.test/"
    allowed = {origin + name: SDK / name for name in BINDINGS}
    allowed[origin + "canvas.mjs"] = SRC / "canvas.mjs"

    def serve(route):
        url = route.request.url
        if url == origin:
            route.fulfill(body="<!doctype html>", content_type="text/html")
        elif url in allowed:
            route.fulfill(path=allowed[url], content_type="text/javascript")
        else:
            route.abort()

    with sync_playwright() as p:
        exe = shutil.which("chromium") if engine == "chromium" else None
        browser = getattr(p, engine).launch(executable_path=exe)
        try:
            page = browser.new_page()
            page.context.route("**/*", serve)
            page.goto(origin)
            result = page.evaluate("async a => (await import('./canvas.mjs')).measure(a)", args)
            return dict(version=browser.version, **result)
        finally:
            browser.close()


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    modules, files, rust = prepare()
    payload = dict(files=files, labels=LABELS, rust=rust, width=WIDTH, height=HEIGHT,
                   passes=PASSES, rounds=ROUNDS, reverse=args.reverse)
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    path = HERE / ("reverse.json" if args.reverse else "forward.json")
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "canvas", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, payload)
                print(name, {k: round(median(v) / PASSES, 4) for k, v in results[name]["samples"].items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, reverse=args.reverse, affinity=[args.cpu], conditions=conditions,
                sources=sources(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
