"""Build an offline Rune Paint page from Kern source and local scene packets."""
import base64
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs/web"
OUT = ROOT / "build/kern-paint.html"


def encoded(path):
    return base64.b64encode(path.read_bytes()).decode()


def bundle():
    page = Path(__file__).with_name("paint.html").read_text()
    sdk = (WEB / "kern.mjs").read_text()
    worker = (WEB / "worker.mjs").read_text()
    header = "import { loadKern, loadKernStream } from './kern.mjs'"
    url = "new URL('worker.mjs', import.meta.url)"
    if worker.count(header) != 1 or sdk.count(url) != 1:
        raise ValueError("Check the offline worker entry point")
    # A classic blob worker also works for local file origins in Chromium.
    inline = sdk.replace(url, "workerURL")
    worker = "'use strict'\n" + inline.replace("export ", "") + "\n" + worker.replace(header, "")
    packets = {name: encoded(ROOT / f"docs/{name}.krs")
               for name in ("paint", "transforms", "blur", "images", "backdrop")}
    variables = {
        "mark": encoded(ROOT / "docs/mark.svg"),
        "sdk": inline.replace("new Worker(workerURL, { type: 'module' })", "new Worker(workerURL)"),
        "worker": json.dumps(worker).replace("<", "\\u003c"),
        "module": encoded(ROOT / "build/paint.wasm"),
        "packets": json.dumps(packets),
    }
    for key, value in variables.items():
        marker = "{{" + key + "}}"
        if page.count(marker) != 1:
            raise ValueError(f"Missing or duplicate placeholder {key}")
        page = page.replace(marker, value)
    return page


if __name__ == "__main__":
    subprocess.run(["make", "wasm-paint"], cwd=ROOT, check=True)
    OUT.write_text(bundle())
    print(OUT)
