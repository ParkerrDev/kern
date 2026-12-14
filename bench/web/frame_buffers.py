"""Compare fresh worker pixels, returned buffers and bitmaps with the same Slop module."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys
from zipfile import ZipFile

from bitmap_probe import replace
from build import OUT, SRC
from canvas import ENGINES, HEIGHT, PASSES, ROUNDS, SDK, WIDTH
from counter_memory import identity
from footprint import ARCHIVE

HERE = OUT / "frame-buffers"
BINDINGS = ("slop.mjs", "kern.mjs", "worker.mjs", "library.mjs", "chunks.mjs")
LABELS = ("Slop main", "Worker bytes", "Worker recycle", "Worker bitmap", "Worker copy")


def driver():
    text = (SRC / "canvas.mjs").read_text()
    text = replace(text, "import { createKernWorker, loadKern } from './kern.mjs'",
                   "import { createSlopWorker, loadSlop } from './slop.mjs'")
    text = text.replace("createKernWorker(", "createSlopWorker(").replace("loadKern(", "loadSlop(")
    text = text.replace("Kern ", "Slop ")
    text = replace(text, "for (const key of labels) {",
                   "for (const key of (reverse ? labels.slice().reverse() : labels)) {")
    text = replace(text, "samples, order, verified}", "samples, order, verified, creation:[...runners.keys()]}")
    return replace(text, "    if (name === 'Worker bitmap')", """    if (name === 'Worker recycle') {
      let pixels = new Uint8ClampedArray(width*height*4)
      return async rows => {
        for (const [x,y,t] of rows) {
          pixels = await worker.renderTransferred(pixels, width, height, x, y, t)
          ctx.putImageData(new ImageData(pixels, width, height), 0, 0)
        }
      }
    }
    if (name === 'Worker bitmap')""")


def sources():
    paths = [SRC / "frame_buffers.py", SRC / "canvas.mjs", SRC / "bitmap_probe.py"]
    result = {str(p):identity(p.read_bytes())["sha256"] for p in paths}
    result["built/canvas.mjs"] = identity(driver().encode())["sha256"]
    return result


def assets():
    with ZipFile(ARCHIVE) as archive:
        files = {name:archive.read("slop-web/" + name) for name in (*BINDINGS, "ripples-simd.wasm")}
    for name, raw in files.items():
        if (SDK / name).read_bytes() != raw:
            raise ValueError(f"Different SDK file {name}")
    return files


def measure(engine, args, files):
    from playwright.sync_api import sync_playwright
    origin = "https://slop.test/"
    allowed = {origin + key:files[key] for key in BINDINGS}
    allowed[origin + "canvas.mjs"] = driver().encode()

    def serve(route):
        url = route.request.url
        if url == origin:
            route.fulfill(body="<!doctype html>", content_type="text/html")
        elif url in allowed:
            route.fulfill(body=allowed[url], content_type="text/javascript")
        else:
            route.abort()

    with sync_playwright() as p:
        exe = shutil.which("chromium") if engine == "chromium" else None
        browser = getattr(p, engine).launch(executable_path=exe)
        try:
            page = browser.new_page()
            page.context.route("**/*", serve)
            page.goto(origin)
            data = page.evaluate("async a => (await import('./canvas.mjs')).measure(a)", args)
            return dict(version=browser.version, **data)
        finally:
            browser.close()


def study(cpu, folder):
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    files = assets()
    module = base64.b64encode(files["ripples-simd.wasm"]).decode()
    payload = dict(files={"Slop SIMD":module}, labels=LABELS, width=WIDTH, height=HEIGHT,
                   passes=PASSES, rounds=ROUNDS)
    log = folder / "frames.host.json"
    results = {}
    with Capture(log, exclude=[cpu]) as session:
        os.sched_setaffinity(0, [cpu])
        for reverse, side in enumerate(("forward", "reverse")):
            results[side] = {}
            for j, name in enumerate(ENGINES[::-1] if reverse else ENGINES):
                with session.trial("web", "canvas", reverse * len(ENGINES)+j):
                    run = measure(name, dict(payload, reverse=bool(reverse)), files)
                    results[side][name] = run
                    print(name, side, {k:round(median(v)/PASSES, 4)
                                       for k, v in run["samples"].items()}, flush=True)
    host = audit(log)
    conditions = {k:host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions["observer"] = host["observer"]["affinity"]
    record = dict(assets={k:identity(v) for k,v in files.items()}, affinity=[cpu], conditions=conditions,
                  sources=sources(), engines=results)
    (folder / "frames.json").write_text(json.dumps(record, separators=(",", ":"))+"\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cpu", type=int, required=True)
    cli.add_argument("--output", type=Path, default=HERE)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available CPU")
    args.output.mkdir(parents=True, exist_ok=True)
    study(args.cpu, args.output)
