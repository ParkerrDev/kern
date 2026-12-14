"""Capture complete RGBA output for the offline mixed-scene suite."""

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from rune.paint.build import build, unit
from rune.paint.capture import REVISION, reference
from rune.paint.capture_coverage import inspect, verify_frame
from rune.paint.demo import scene as mark
from rune.paint.scene import pack
from rune.paint.scenes import scenes, strips


def capture(binary):
    cases = {}
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "scene.json"
        renderer = Path(tmp) / "paint"
        build(unit(), "x86_64", renderer)
        for name, scene in [
            *scenes(),
            ("strips", strips()),
            ("mark", mark()),
            ("transforms", mark(True)),
        ]:
            file.write_text(json.dumps(scene, allow_nan=False))
            packet = pack(scene)
            # Pixel reports are incomplete inside isolated layers and effects.
            # Retain a byte sequence only after the upstream frame digest agrees.
            if name.startswith("layer-") or name in {
                "strips",
                "effect-on-canvas",
                "tiny-dashes",
                "mark",
                "transforms",
            }:
                rgba = subprocess.check_output([renderer], input=packet, timeout=15)
            else:
                rgba = bytearray()
                for y in range(scene["height"]):
                    for x in range(scene["width"]):
                        rgba.extend(inspect(binary, file, x, y)["resolved_rgba"])
            try:
                verify_frame(binary, file, rgba)
            except ValueError as error:
                raise ValueError(f"full-frame mismatch in {name}") from error
            if name in cases:
                raise ValueError(f"duplicate case {name}")
            cases[name] = {"input_sha256": hashlib.sha256(packet).hexdigest()}
            if len(rgba) > 4096:
                cases[name]["rgba_sha256"] = hashlib.sha256(rgba).hexdigest()
            else:
                cases[name]["rgba"] = rgba.hex()
    return {"revision": REVISION, "cases": cases}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    args = cli.parse_args()
    print(
        json.dumps(capture(reference(args.source, args.target_dir.resolve())), indent=2)
    )
