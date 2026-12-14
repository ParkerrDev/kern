"""Check the renderer bytes, pixel counts, schedules, timing samples and published tables."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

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


def code_rows(folder, names, hashes):
    record = json.loads((folder / "tiers.json").read_text())
    data = record["modules"]
    if tuple(data) != names[:-2]:
        raise ValueError("Unexpected renderer code samples")
    for name, row in data.items():
        values = [row[key] for key in ("bytes", "liftoff", "turbofan")]
        if hashes[name] != row["sha256"] or any(type(n) is not int or n <= 0 for n in values):
            raise ValueError(f"Unexpected machine code sizes for {name}")
        yield "| " + " | ".join([name, *map(str, values)]) + " |"


def verify_archive(folder, digests, names, copies, pairs, previous, controls, document):
    for key, digest in digests.items():
        raw = (folder / (key+".json")).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Changed {key} measurements in {folder}")
    scene = json.loads((folder / "scene.json").read_text())
    hashes = scene["sha256"]
    old = json.loads(previous.read_text())["sha256"]
    if (tuple(hashes) != names or any(hashes[name] != old[name] for name in controls) or
            any(hashes[name] != hashes[base] for name,base in copies.items())):
        raise ValueError(f"Renderer controls differ in {folder}")
    doc = document.read_text()
    tables = paired_tables(folder, hashes, scene["sources"], names, pairs)
    if "\n".join(code_rows(folder, names, hashes)) not in doc or any(table not in doc for table in tables):
        raise ValueError(f"Renderer comparisons changed in {document}")
    return hashes


def published():
    controls = ("Relaxed", "Halfwords", "AS shift", "AS all", "Local")
    verify_archive(ARCHIVE, DIGESTS, NAMES, COPIES, PAIRS, BASE, controls, SRC / "stack-frames.md")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    print(*paired_tables(args.input, hashes, sources(), NAMES, PAIRS), sep="\n\n")
