"""Compare routes to a canvas with one worker and request per stream of frames."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys

import canvas
from build import OUT, SRC
from counter_memory import identity
from events import ROUNDS, SDK
from pixels import WIDTH, HEIGHT

HERE = OUT / "bitmap"
HISTORY = SRC / "history" / "canvas"
LABELS = ("Worker bytes", "Worker canvas", "Worker hint", "Worker image", "Worker main")
PASSES = 8


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Review {old!r} before changing the worker")
    return text.replace(old, new)


def variants():
    kernel = (HISTORY / "kern.mjs").read_text()
    worker = (HISTORY / "worker.mjs").read_text()
    host = replace(kernel, "renderBitmap: (...args) => call('renderBitmap', args)", """renderBitmap: async (...args) => {
        const pixels = await call('render', args)
        return createImageBitmap(new ImageData(pixels, args[0], args[1]))
      }""")
    hint = replace(worker, "canvas.getContext('2d')", "canvas.getContext('2d', {willReadFrequently:true})")
    start, stop = worker.index("let drawing"), worker.index("const writers")
    image = worker[:start] + worker[stop:]
    image = replace(image, "const bitmap = renderBitmap(...args)", """const pixels = kernel.render(...args)
      const bitmap = await createImageBitmap(new ImageData(pixels, args[0], args[1]))""")
    files = {"kern.mjs": kernel}
    for name in LABELS:
        key = name.split()[1]
        files[key + "/kern.mjs"] = host if key == "main" else kernel
        files[key + "/worker.mjs"] = {"hint": hint, "image": image}.get(key, worker)
    driver = (SRC / "canvas.mjs").read_text()
    driver = replace(driver, "const worker = await createKernWorker(module)",
                     "const api = await import('./' + name.split(' ')[1] + '/kern.mjs')\n"
                     "    const worker = await api.createKernWorker(module)")
    files["canvas.mjs"] = replace(driver, "name === 'Worker bitmap'", "name !== 'Worker bytes'")
    return files


def sources():
    paths = (SRC / "bitmap_probe.py", SRC / "canvas.mjs", HISTORY / "kern.mjs", HISTORY / "worker.mjs")
    result = {str(p): identity(p.read_bytes())["sha256"] for p in paths}
    result.update({"built/" + k: identity(v.encode())["sha256"] for k, v in variants().items()})
    return result


def measure(engine, args):
    from playwright.sync_api import sync_playwright
    origin = "https://kern.test/"
    allowed = {origin + name: data for name, data in variants().items()}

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


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--cpu", type=int, required=True)
    args = cli.parse_args()
    if args.cpu not in os.sched_getaffinity(0):
        cli.error("Supply an available --cpu")
    HERE.mkdir(parents=True, exist_ok=True)
    data = (SDK / "ripples-simd.wasm").read_bytes()
    payload = dict(files={"Kern SIMD": base64.b64encode(data).decode()}, labels=LABELS,
                   width=WIDTH, height=HEIGHT, passes=PASSES, rounds=ROUNDS)
    sys.path.insert(0, str(Path.cwd()))
    from evaluation.observe import Capture
    from evaluation.observe.report import audit
    log = HERE / "bitmap.host.json"
    results = {}
    with Capture(log, exclude=[args.cpu]) as session:
        os.sched_setaffinity(0, [args.cpu])
        for reverse in (False, True):
            side = "reverse" if reverse else "forward"
            results[side] = {}
            engines = canvas.ENGINES
            with session.trial("web", "bitmap", int(reverse)):
                for name in (engines[::-1] if reverse else engines):
                    run = measure(name, dict(payload, reverse=reverse))
                    results[side][name] = run
                    print(name, side, {k: round(median(v) / PASSES, 4)
                                       for k, v in run["samples"].items()}, flush=True)
    host = audit(log)
    conditions = {k: host[k] for k in ("samples", "risks", "gaps", "review", "acceptance")}
    conditions.update(observer=host["observer"]["affinity"], profile=host["initial"]["profile"],
                      ac=host["initial"]["ac"])
    record = dict(module=identity(data), affinity=[args.cpu], conditions=conditions,
                  sources=sources(), engines=results)
    (HERE / "bitmap.json").write_text(json.dumps(record, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
