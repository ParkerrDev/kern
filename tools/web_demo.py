"""Bundle the reviewed Metal Lang web example for use without an HTTP server."""
import base64
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs/web"
OUT = ROOT / "build/metallang-web.html"


def data(file, mime):
    return "data:" + mime + ";base64," + base64.b64encode(file.read_bytes()).decode()


def bundle():
    # This is a fixed template, not a general-purpose asset inliner.
    page = (WEB / "index.html").read_text()
    # Inlined assets do not need the site's cache keys.
    page = re.sub(r'\?v=[0-9a-f]{12}(?=")', '', page)
    for path in ("../site.css", "web.css"):
        link = f'<link rel="stylesheet" href="{path}">'
        page = page.replace(link, "<style>" + (WEB / path).read_text() + "</style>")
    fonts = ROOT / "docs/fonts"
    font = data(fonts / "inter-latin.woff2", "font/woff2")
    license_text = (fonts / "inter-license.txt").read_text()
    page = page.replace("url(fonts/inter-latin.woff2)", f"url({font})")
    page = page.replace("@font-face", f"/* {license_text} */\n@font-face")
    for path in ("../mark.svg", "../logos/github.svg"):
        page = page.replace(f'"{path}"', f'"{data(WEB / path, "image/svg+xml")}"')
    page = page.replace('href="../"', 'href="https://parkerrdev.github.io/metal-lang/"')
    page = page.replace('href="../downloads/', 'href="https://parkerrdev.github.io/metal-lang/downloads/')
    for name, mime in (("ripples.kn", "text/plain"),
                       ("ripples.wasm", "application/wasm"), ("ripples-simd.wasm", "application/wasm")):
        link = f'href="{name}" download'
        if page.count(link) != 1:
            raise ValueError(f"Expected one download link for {name}")
        page = page.replace(link, f'href="{data(WEB / name, mime)}" download="{name}"')

    bindings = (WEB / "kern.mjs").read_text()
    demo = (WEB / "demo.mjs").read_text().removeprefix("import { loadMetalLang } from './metallang.mjs'")
    for name in ("ripples.wasm", "ripples-simd.wasm"):
        binary = (WEB / name).read_bytes()
        url = f"new URL('{name}', import.meta.url)"
        if binary != (ROOT / "build" / name).read_bytes() or demo.count(url) != 1:
            raise ValueError(f"Review the demo and compiler output for {name}")
        # The loader selects one of the two embedded download URLs before fetching.
        source = f"""document.querySelector('a[download="{name}"]').href"""
        demo = demo.replace(url, source)
    script = f'<script type="module">{bindings}\nconst loadMetalLang = loadKern;\n{demo}</script>'
    return page.replace('<script type="module" src="demo.mjs"></script>', script)


if __name__ == "__main__":
    subprocess.run(["make", "wasm"], cwd=ROOT, check=True)
    OUT.write_text(bundle())
    print(OUT)
