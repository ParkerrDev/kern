"""Measure standalone SVG and Kern icons only after six raster comparisons."""
import argparse
import csv
import io
import json
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path

from bench.recount import ENCODINGS
from forms import icon, source

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "forms/icons"
TOOLS = ROOT / "build/svgo"
CONFIG = ROOT / "bench/forms/svgo/svgo.config.mjs"
REPORT = ROOT / "docs/icon-optimized.csv"
WIDTHS = (16, 24, 32, 48, 96, 192)


def optimize(documents):
    installed = TOOLS / "node_modules/svgo/package.json"
    if json.loads(installed.read_bytes())["version"] != "4.1.0":
        raise ValueError("use the locked SVGO 4.1.0 package")
    with tempfile.TemporaryDirectory(dir=TOOLS) as tmp:
        inputs = Path(tmp) / "inputs"
        outputs = Path(tmp) / "outputs"
        inputs.mkdir()
        outputs.mkdir()
        for name, text in documents.items():
            (inputs / f"{name}.svg").write_text(text)
        subprocess.run(
            [TOOLS / "node_modules/.bin/svgo", "--quiet", "--config", CONFIG,
             "--folder", inputs, "--output", outputs],
            check=True, timeout=30, cwd=TOOLS,
        )
        return {name: (outputs / f"{name}.svg").read_text() for name in documents}


def render(text, width):
    return subprocess.check_output(
        ["rsvg-convert", "--width", str(width)], input=text.encode(), timeout=5,
    )


def verify(name, original, compact, optimized):
    root = ET.fromstring(optimized)
    if (root.tag != f"{{{icon.NS}}}svg" or
            root.get("viewBox") != ET.fromstring(original).get("viewBox")):
        raise ValueError(f"{name} lost its standalone SVG canvas")
    for width in WIDTHS:
        reference = render(original, width)
        for label, text in (("Kern export", compact), ("SVGO", optimized)):
            if render(text, width) != reference:
                raise ValueError(f"{name} {label} changed the raster at width {width}")


def representations():
    originals = {p.stem: p.read_text() for p in sorted(CORPUS.glob("*.svg"))}
    drawings = {name: icon.from_svg(xml) for name, xml in originals.items()}
    compact = {name: icon.svg(drawing) for name, drawing in drawings.items()}
    optimized = optimize(compact)
    for name, drawing in drawings.items():
        body = icon.encode(drawing)
        named = f"icon a{{{body}}}"
        assets, rest = source.parse(named)
        if rest or assets["a"].value != drawing or icon.parse(body) != drawing:
            raise ValueError(f"{name} changed in Kern")
        svg = compact[name]
        if icon.from_svg(svg) != drawing:
            raise ValueError(f"{name} changed during SVG normalization")
        verify(name, originals[name], svg, optimized[name])
        yield name, {"Kern": body, "Kern named": named, "SVG": svg, "SVGO": optimized[name]}


def report():
    import tiktoken

    if tiktoken.__version__ != "0.14.0":
        raise ValueError("use tiktoken 0.14.0")
    encoders = [tiktoken.get_encoding(name) for name in ENCODINGS]
    result = io.StringIO()
    writer = csv.writer(result, lineterminator="\n")
    writer.writerow(["kind", "case", "format", "bytes", "sha256", *ENCODINGS])
    for name, versions in representations():
        for label, text in versions.items():
            data = text.encode()
            counts = [len(enc.encode_ordinary(text)) for enc in encoders]
            writer.writerow(["icon", name, label, len(data), sha256(data).hexdigest(), *counts])
    return result.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = report()
    if args.check:
        if data != REPORT.read_text():
            parser.error("stale optimized icon measurements")
    else:
        REPORT.write_text(data)


if __name__ == "__main__":
    main()
