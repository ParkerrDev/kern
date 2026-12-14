"""Compare varied canvases directly with the pinned Rune CPU renderer."""

import argparse
import json
import random
import struct
import subprocess
import tempfile
from pathlib import Path

from blake3 import blake3

from rune.harness import TARGETS
from rune.paint.build import build, unit
from rune.paint.capture import reference
from rune.paint.capture_coverage import instance, triangle
from rune.paint.test_coverage import record


def scenes():
    rng = random.Random(13279)

    def coordinate(extent):
        return rng.randrange(-extent * 2, extent * 10) / 8

    def point(w, h):
        return [coordinate(w), coordinate(h)]

    for _ in range(120):
        w, h = rng.randint(1, 97), rng.randint(1, 79)

        layers = []
        for j in range(rng.randint(1, 20)):
            alpha = rng.randrange(1, 257) / 256
            layer = triangle(
                [point(w, h) for _ in range(3)],
                rng.randrange(8),
                alpha,
                [alpha * rng.randrange(257) / 256 for _ in range(3)],
            )
            layer["rect"] = [0, 0, w, h]
            if j % 4 == 0:
                layer["rect"] = [
                    *point(w, h),
                    rng.randrange(w * 16) / 8,
                    rng.randrange(h * 16) / 8,
                ]
            layer["clip"] = [0, 0, w, h] if j % 3 else [*point(w, h), *point(w, h)]
            layers.append(layer)
        yield w, h, layers


def compare(binary, directory):
    commands = {}
    for arch, runner in TARGETS:
        path = directory / arch
        build(unit(), arch, path)
        commands[arch] = [*runner, path]
    file = directory / "scene.json"
    pixels = frames = 0
    for w, h, layers in scenes():
        scene = {
            "width": w,
            "height": h,
            "clear": [0] * 4,
            "primitives": [instance(i, t) for i, t in enumerate(layers, 1)],
            "atlas": {"width": 1, "height": 1, "data": [0]},
        }
        file.write_text(json.dumps(scene))
        expected = subprocess.check_output(
            [binary, "--scene", file], text=True, timeout=10
        ).strip()
        packet = struct.pack("<III", w, h, len(layers)) + b"".join(map(record, layers))
        for arch, command in commands.items():
            rgba = subprocess.check_output(command, input=packet, timeout=10)
            actual = "blake3=" + blake3(rgba).hexdigest()
            if len(rgba) != 4 * w * h or actual != expected:
                raise AssertionError((arch, frames, w, h, actual, expected, scene))
        pixels += w * h
        frames += 1
    print(
        f"{frames} frames, {pixels} pixels matched per target on {', '.join(commands)}"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        compare(reference(args.source, args.target_dir.resolve()), Path(tmp))
