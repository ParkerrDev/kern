"""Time a full call to an already initialized worker on identical rolling sums."""
import argparse
import json
import os
from pathlib import Path
import shutil
from statistics import median
import subprocess
import sys

from build import OUT, SRC, run
from carry import COUNT, EXTRA
from counter_memory import identity
from events import ENGINES, ROUNDS, SDK
from pages import binaries

HERE = OUT / "delivery"
NAMES = ("Kern", "Grouped", *EXTRA)
MODES = ("copy", "move")
LABELS = [f"{mode} {name}" for mode in MODES for name in NAMES]
BINDINGS = ("kern.mjs", "library.mjs", "library-worker.mjs")
DRIVERS = ("delivery.mjs", "delivery-peer.mjs", "readings.mjs")


def sources():
    paths = [SDK / name for name in BINDINGS] + [SRC / name for name in (*DRIVERS, "delivery.py", "pages.py")]
    return {str(path): identity(path.read_bytes())["sha256"] for path in paths}


def prepare():
    for kind in ("sdk", "peer"):
        folder = HERE / kind
        folder.mkdir(parents=True, exist_ok=True)
        for name in BINDINGS:
            data = (SDK / name).read_bytes()
            if kind == "peer" and name == "library-worker.mjs":
                if data.count(b"from './library.mjs'") != 1:
                    raise ValueError("Review the peer import")
                data = data.replace(b"from './library.mjs'", b"from '../delivery-peer.mjs'")
            (folder / name).write_bytes(data)
    for name in DRIVERS:
        shutil.copyfile(SRC / name, HERE / name)


def measure(engine, args):
    if engine == "node":
        proc = subprocess.run(["node", HERE / "delivery.mjs"], input=json.dumps(args), check=True,
                              text=True, stdout=subprocess.PIPE)
        return dict(version=run("node", "--version"), **json.loads(proc.stdout))
    from playwright.sync_api import sync_playwright
    origin = "https://kern.test/"
    allowed = {origin + f"{kind}/{name}": HERE / kind / name
               for kind in ("peer", "sdk") for name in BINDINGS}
    allowed.update({origin + name: HERE / name for name in DRIVERS})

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
            result = page.evaluate("async a => (await import('./delivery.mjs')).measure(a)", args)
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
    modules, files = binaries(NAMES)
    prepare()
    payload = dict(files=files, names=NAMES, labels=LABELS, count=COUNT, rounds=ROUNDS, reverse=args.reverse)
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    path = HERE / ("reverse.json" if args.reverse else "forward.json")
    log = path.with_suffix(".host.json")
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        with session.trial("web", "delivery", int(args.reverse)):
            for name in (ENGINES[::-1] if args.reverse else ENGINES):
                results[name] = measure(name, payload)
                print(name, {k: round(median(v), 3) for k, v in results[name]["samples"].items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    data = dict(modules=modules, reverse=args.reverse, affinity=[args.cpu], conditions=conditions,
                sources=sources(), engines=results)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
