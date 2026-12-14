"""Bundle the reviewed Kern web example for use without an HTTP server."""
import base64
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs/web"
OUT = ROOT / "build/kern-web.html"


def data(file, mime):
    return "data:" + mime + ";base64," + base64.b64encode(file.read_bytes()).decode()


def bundle():
    # This is a fixed template, not a general-purpose asset inliner.
    page = (WEB / "index.html").read_text()
    for path in ("../site.css", "web.css"):
        link = f'<link rel="stylesheet" href="{path}">'
        page = page.replace(link, "<style>" + (WEB / path).read_text() + "</style>")
    for path in ("../mark.svg", "../logos/github.svg"):
        page = page.replace(f'"{path}"', f'"{data(WEB / path, "image/svg+xml")}"')
    page = page.replace('href="../"', 'href="https://parkerrdev.github.io/kern/"')
    for name, mime in (("ripples.kn", "text/plain"), ("kern.mjs", "text/javascript"),
                       ("ripples.wasm", "application/wasm")):
        page = page.replace(f'href="{name}" download',
                            f'href="{data(WEB / name, mime)}" download="{name}"')

    bindings = (WEB / "kern.mjs").read_text()
    demo = (WEB / "demo.mjs").read_text().removeprefix("import { loadKern } from './kern.mjs'")
    binary = (WEB / "ripples.wasm").read_bytes()
    if binary != (ROOT / "build/ripples.wasm").read_bytes():
        raise ValueError("Published module differs from the current compiler output")
    demo = demo.replace("new URL('ripples.wasm', import.meta.url)", f"new Uint8Array({list(binary)})")
    script = f'<script type="module">{bindings}\n{demo}</script>'
    return page.replace('<script type="module" src="demo.mjs"></script>', script)


if __name__ == "__main__":
    subprocess.run(["make", "wasm"], cwd=ROOT, check=True)
    OUT.write_text(bundle())
    print(OUT)
