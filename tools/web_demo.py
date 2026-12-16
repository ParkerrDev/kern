"""Bundle the reviewed Metal web example for use without an HTTP server."""
import base64
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs/web"
OUT = ROOT / "build/metal-web.html"
SHADERS = ("ripples-hd", "eclipse", "contours", "prism", "halftone")
TEXTURES = ("metal.webp", "reflection.webp")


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
    assets = ["ripples-hd-simd.wasm", "header.mjs", "../effects/header-scalar.wasm"]
    assets.extend(f"{name}.{ext}" for name in SHADERS for ext in ("metl", "wasm"))
    assets.extend(f"../effects/{name}.{ext}" for name in ("header", "motion") for ext in ("metl", "wasm"))
    types = {".wasm": "application/wasm", ".mjs": "text/javascript"}
    embedded = {path: data(WEB / path, types.get(Path(path).suffix, "text/plain")) for path in assets}
    for name in ("ripples.wasm", "ripples-simd.wasm"):
        if (WEB / name).read_bytes() != (ROOT / "build" / name).read_bytes():
            raise ValueError(f"Review the demo and compiler output for {name}")

    # Keep the library's private helpers separate from the core module's scope.
    core = (WEB / "kern.mjs").read_text()
    library = (WEB / "library.mjs").read_text()
    header = (WEB / "header.mjs").read_text()
    demo = (WEB / "demo.mjs").read_text()
    demo = re.sub(r"^import { loadHeader } from './header.mjs[?]v=[0-9a-f]{12}'\n", "", demo, flags=re.MULTILINE)
    if not (library.startswith("import { compileKern, createKernMap, workerRows } from './kern.mjs'")
            and demo.startswith("import { compileMetal, loadMetal, loadMetalLibrary, supportsMetalTaskBatches } from './metal.mjs'")
            and demo.count("const embedded = {}") == 1):
        raise ValueError("Review the offline bindings and asset map")
    library = re.sub(r"^export ", "", library.partition("\n")[2], flags=re.MULTILINE)
    demo = demo.partition("\n")[2].replace("const embedded = {}", "const embedded = " + json.dumps(embedded))
    script = f"""<script type="module">
{core}
const compileMetal = compileKern
const loadMetal = loadKern
const {{ loadMetalLibrary, supportsMetalTaskBatches }} = (() => {{
{library}
return {{ loadMetalLibrary: loadKernLibrary, supportsMetalTaskBatches: supportsKernTaskBatches }}
}})()
{header}
{demo}
</script>"""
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
