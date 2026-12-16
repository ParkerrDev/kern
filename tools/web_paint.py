"""Build an offline Rune Paint page from Metal Lang source and local scene packets."""

import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "docs/web"
sys.path.insert(0, str(ROOT))
from rune.paint.capacity import COMPACT, FULL


def encoded(path):
    return base64.b64encode(path.read_bytes()).decode()


def bundle(compact=False, *, binary=None):
    profile = COMPACT if compact else FULL
    name = "paint-compact" if compact else "paint"
    page = Path(__file__).with_name("paint.html").read_text()
    sdk = (WEB / "kern.mjs").read_text()
    worker = (WEB / "worker.mjs").read_text()
    header = "import { loadKern, loadKernStream } from './kern.mjs'"
    url = "new URL('worker.mjs', import.meta.url)"
    if worker.count(header) != 1 or sdk.count(url) != 1:
        raise ValueError("Check the offline worker entry point")
    # A classic blob worker also works for local file origins in Chromium.
    inline = sdk.replace(url, "workerURL")
    worker = (
        "'use strict'\n"
        + inline.replace("export ", "")
        + "\n"
        + worker.replace(header, "")
    )
    packets = {
        name: encoded(ROOT / f"docs/{name}.krs")
        for name in ("paint", "transforms", "blur", "images", "backdrop")
    }
    variables = {
        "mark": encoded(ROOT / "docs/mark.svg"),
        "sdk": inline.replace(
            "new Worker(workerURL, { type: 'module' })", "new Worker(workerURL)"
        ),
        "worker": json.dumps(worker).replace("<", "\\u003c"),
        "module": encoded(binary if binary is not None else ROOT / f"build/{name}.wasm"),
        "name": name,
        "side": str(profile.side),
        "notice": (
            "Compact mode accepts up to 1,024 × 1,024 pixels, 512 × 512 atlases and 4,096 records."
            if compact
            else "Metal Lang renders every pixel in a WebAssembly worker."
        ),
        "packets": json.dumps(packets),
    }
    for key, value in variables.items():
        marker = "{{" + key + "}}"
        if page.count(marker) != 1:
            raise ValueError(f"Missing or duplicate placeholder {key}")
        page = page.replace(marker, value)
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--compact",
        action="store_true",
        help="build a smaller renderer for limited devices",
    )
    args = parser.parse_args()
    if args.compact:
        subprocess.run(["make", "kern"], cwd=ROOT, check=True)
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "rune.paint.build",
                "--compact",
                "--target",
                "wasm32",
                "-o",
                "build/paint-compact.wasm",
            ],
            cwd=ROOT,
            check=True,
        )
    else:
        subprocess.run(["make", "wasm-paint"], cwd=ROOT, check=True)
    dest = (
        ROOT
        / "build"
        / ("metallang-paint-compact.html" if args.compact else "metallang-paint.html")
    )
    dest.write_text(bundle(args.compact))
    print(dest)
