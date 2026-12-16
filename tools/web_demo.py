"""Bundle the reviewed Metal web example for use without an HTTP server."""
import base64
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs/web"
OUT = ROOT / "build/metal-web.html"


def data(file, mime):
    return "data:" + mime + ";base64," + base64.b64encode(file.read_bytes()).decode()


def bundle():
    # This is a fixed template, not a general-purpose asset inliner.
    page = (WEB / "index.html").read_text()
    # Inlined assets do not need the site's cache keys.
    page = re.sub(r'\?v=[0-9a-f]{12}(?=")', '', page)
    for path in ("../site.css", "web.css", "../finish.css"):
        link = f'<link rel="stylesheet" href="{path}">'
        if page.count(link) != 1:
            raise ValueError(f"Expected one stylesheet for {path}")
        page = page.replace(link, "<style>" + (WEB / path).read_text() + "</style>")
    fonts = ROOT / "docs/fonts"
    font = data(fonts / "inter-latin.woff2", "font/woff2")
    license_text = (fonts / "inter-license.txt").read_text()
    page = page.replace("url(fonts/inter-latin.woff2)", f"url({font})")
    page = page.replace("@font-face", f"/* {license_text} */\n@font-face")
    for path in ("../mark.svg", "../logos/github.svg"):
        page = page.replace(f'"{path}"', f'"{data(WEB / path, "image/svg+xml")}"')
    page = page.replace('href="../"', 'href="https://metal-lang.org/"')
    page = page.replace('href="../downloads/', 'href="https://metal-lang.org/downloads/')
    for name, mime in (("ripples.kn", "text/plain"),
                       ("ripples.wasm", "application/wasm"), ("ripples-simd.wasm", "application/wasm")):
        link = f'href="{name}" download'
        filename = name
        if name == "ripples.kn":
            filename = "ripples.mlang"
            link += f'="{filename}"'
        if page.count(link + ">") != 1:
            raise ValueError(f"Expected one download link for {name}")
        page = page.replace(link, f'href="{data(WEB / name, mime)}" download="{filename}"')

    bindings = (WEB / "kern.mjs").read_text()
    demo = (WEB / "demo.mjs").read_text().removeprefix("import { loadMetal } from './metal.mjs'")
    for name in ("ripples.wasm", "ripples-simd.wasm"):
        binary = (WEB / name).read_bytes()
        url = f"new URL('{name}', import.meta.url)"
        if binary != (ROOT / "build" / name).read_bytes() or demo.count(url) != 1:
            raise ValueError(f"Review the demo and compiler output for {name}")
        # The loader selects one of the two embedded download URLs before fetching.
        source = f"""document.querySelector('a[download="{name}"]').href"""
        demo = demo.replace(url, source)
    script = f'<script type="module">{bindings}\nconst loadMetal = loadKern;\n{demo}</script>'
    page = page.replace('<script type="module" src="demo.mjs"></script>', script)
    # An inline classic script ignores defer. Run after the controls exist.
    finish = (ROOT / "docs/finish.js").read_text()
    motion = data(ROOT / "docs/effects/motion.wasm", "application/wasm")
    finish = re.sub(r'"effects/motion[.]wasm[?]v=[0-9a-f]{12}"', f'"{motion}"', finish)
    page = page.replace('<script defer src="../finish.js"></script>',
                        f'<script type="module">{finish}</script>')
    if re.search(r'<script\b[^>]*\bsrc=|<link rel="stylesheet"', page):
        raise ValueError("External dependency in offline demo")
    return page


if __name__ == "__main__":
    subprocess.run(["make", "wasm"], cwd=ROOT, check=True)
    OUT.write_text(bundle())
    print(OUT)
