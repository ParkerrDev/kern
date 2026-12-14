"""Time the actual demo renderer with interchangeable scalar pixel functions."""
import argparse
import base64
import hashlib
import json
import platform
from pathlib import Path
from statistics import median

from bench import measure
from build import OUT, build, run


def pixel_body(wat):
    start = wat.index("  (func (;0;) (type 0)")
    end = wat.index("\n  (", start + 1)
    return wat[start:end]


def renderers(variants):
    shader = Path("docs/web/ripples.wasm")
    run("./kern", "build", shader.with_suffix(".kn"), "--target", "wasm32",
        "--batch", "-o", OUT / "demo.wasm")
    if (OUT / "demo.wasm").read_bytes() != shader.read_bytes():
        raise ValueError("Rebuild the published shader before timing it")
    template = run("wasm2wat", shader)
    body = pixel_body(template)
    programs = {}
    for name, spec in variants.items():
        leaf = OUT / f"ripples-{name}.driver.leaf.wasm"
        if hashlib.sha256(leaf.read_bytes()).hexdigest() != spec["sha256"]:
            raise ValueError(f"Stale pixel function for {name}")
        wat = OUT / f"frame-{name}.wat"
        wasm = wat.with_suffix(".wasm")
        wat.write_text(template.replace(body, pixel_body(run("wasm2wat", leaf)), 1))
        run("wat2wasm", wat, "-o", wasm)
        run("wasm-validate", wasm)
        code = wasm.read_bytes()
        if name == "Kern" and code != shader.read_bytes():
            raise ValueError("Frame driver differs from the released demo")
        programs[name] = dict(program=base64.b64encode(code).decode(), bytes=len(code),
                              sha256=hashlib.sha256(code).hexdigest(), leaf=spec["sha256"])
    return programs


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--engines", nargs="+", default=["node"],
                     choices=["node", "chromium", "firefox", "webkit"])
    cli.add_argument("--modules", type=Path)
    cli.add_argument("--output", type=Path, default=OUT / "frames.json")
    args = cli.parse_args()
    modules = json.loads(args.modules.read_text()) if args.modules else build()
    data = dict(versions=modules["versions"], missing=modules["missing"],
                machine=platform.machine(), system=platform.system(), engines={})
    payload = dict(programs=renderers(modules["tasks"]["ripples"]),
                   width=960, height=400, rounds=15, passes=12)
    for name in args.engines:
        result = measure(name, payload, "frames.js")
        data["engines"][name] = result
        print(name, "median ms per frame", " ".join(
            f"{lang} {median(row['ms']) / result['passes']:.3f}"
            for lang, row in result["samples"].items()))
    args.output.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
