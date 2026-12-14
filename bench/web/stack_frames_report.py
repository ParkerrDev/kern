"""Check the renderer bytes, pixel counts, schedules, timing samples and published tables."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from events_report import check_sdk
from stack_frames import BASE, COPIES, NAMES, SRC, modules, sources
from swizzle_report import paired_tables

ARCHIVE = SRC / "history/stack-frames"
DIGESTS = {
    "tiers": "bf05c8a0ba016f4087e05c0c32d343fe620bb519120298957830b672ac5b7cc3",
    "scene": "2cc8a6acce33d9e54434a072bcf7e12e26d83f93b7568f8f7321a605eb5d4c21",
    "wide": "773410473fecfa09e428da8572b2fa437e440acaed176750f02373369cec4104",
}
PAIRS = (("Portable","Halfwords"), ("Portable","AS portable"), ("Stack","Relaxed"),
         ("Stack","AS shift"), ("Stack","AS all"), ("Stack","Copy"), ("AS shift","AS copy"),
         ("Stack Q15","Local"), ("Stack Q15","AS all"))


def code_rows(hashes):
    record = json.loads((ARCHIVE / "tiers.json").read_text())
    data = record["modules"]
    if tuple(data) != NAMES[:-2]:
        raise ValueError("Unexpected renderer code samples")
    for name, row in data.items():
        values = [row[key] for key in ("bytes", "liftoff", "turbofan")]
        if hashes[name] != row["sha256"] or any(type(n) is not int or n <= 0 for n in values):
            raise ValueError(f"Unexpected machine code sizes for {name}")
        yield "| " + " | ".join([name, *map(str, values)]) + " |"


def published():
    for shape, digest in DIGESTS.items():
        raw = (ARCHIVE / (shape+".json")).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Changed {shape} stack measurements")
    scene = json.loads((ARCHIVE / "scene.json").read_text())
    hashes = scene["sha256"]
    previous = json.loads(BASE.read_text())["sha256"]
    if (tuple(hashes) != NAMES or any(hashes[name] != previous[name]
            for name in ("Relaxed", "Halfwords", "AS shift", "AS all", "Local")) or
            any(hashes[name] != hashes[base] for name,base in COPIES.items())):
        raise ValueError("Renderer controls differ")
    if sha256(Path("docs/web/ripples-simd.wasm").read_bytes()).hexdigest() != hashes["Portable"]:
        raise ValueError("The web demo differs from the timed portable renderer")
    check_sdk(dict(bytes=2643, functions=3, optimized=9468, no_inlining=8548,
                   sha256=hashes["Portable"]), "ripples-simd.wasm")
    check_sdk(dict(bytes=2648, functions=3, optimized=9340, no_inlining=8356,
                   sha256=hashes["Stack"]), "ripples-relaxed.wasm")
    doc = (SRC / "stack-frames.md").read_text()
    tables = paired_tables(ARCHIVE, hashes, scene["sources"], NAMES, PAIRS)
    if "\n".join(code_rows(hashes)) not in doc or any(table not in doc for table in tables):
        raise ValueError("Stack frame comparisons changed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    print(*paired_tables(args.input, hashes, sources(), NAMES, PAIRS), sep="\n\n")
