"""Write raw observations. Do not choose a fastest run or discard a slow peer."""
import argparse
import json
import platform
import shutil
from pathlib import Path
from statistics import median
import subprocess
from build import OUT, SRC, build, run


def measure(engine, payload, script="measure.js"):
    if engine == "node":
        result = subprocess.run(["node", SRC / script], check=True, text=True,
                                input=json.dumps(payload), stdout=subprocess.PIPE)
        return dict(version=run("node", "--version"), **json.loads(result.stdout))
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        exe = shutil.which("chromium") if engine == "chromium" else None
        browser = getattr(p, engine).launch(executable_path=exe)
        try:
            page = browser.new_page()
            if script in ("paint.js", "transport.js", "files.js"):
                # A secure local origin enables module workers and SubtleCrypto.
                # Fulfill only local SDK files and the fixture document.
                files = {"https://kern.test/docs/web/" + n: Path("docs/web") / n
                         for n in ("kern.mjs", "worker.mjs", "chunks.mjs")}
                origin = "https://kern.test/bench/web/index.html"

                def serve(route):
                    url = route.request.url
                    if url == origin:
                        route.fulfill(body="<!doctype html>", content_type="text/html")
                    elif url in files:
                        route.fulfill(path=files[url], content_type="text/javascript")
                    else:
                        route.abort()

                page.context.route("**/*", serve)
                page.goto(origin)
                if script == "files.js":
                    page.set_content('<input type="file">')
                    page.locator("input").set_input_files(Path(payload["file"]).resolve())
            page.add_script_tag(content=(SRC / script).read_text())
            return dict(version=browser.version, **page.evaluate("p => measure(p)", payload))
        finally:
            browser.close()


def report(data):
    for name, result in data["engines"].items():
        print(name, result["version"], "median milliseconds per sample")
        for task, peers in result["samples"].items():
            print(task, " ".join(f"{lang} {median(row['ms']):.3f}"
                                 for lang, row in peers.items()))


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", default=["node"],
                     choices=["node", "chromium", "firefox", "webkit"])
    cli.add_argument("--modules", type=Path)
    cli.add_argument("--output", type=Path, default=OUT / "results.json")
    args = cli.parse_args()
    modules = json.loads(args.modules.read_text()) if args.modules else build()
    payload = dict(tasks=modules["tasks"], rounds=15, passes=768)
    data = dict(versions=modules["versions"], missing=modules["missing"],
                machine=platform.machine(), system=platform.system(), engines={})
    for name in args.engines:
        data["engines"][name] = measure(name, payload)
    args.output.write_text(json.dumps(data, indent=2) + "\n")
    report(data)


if __name__ == "__main__":
    main()
