"""Compare the Kern renderer with complete scenes from Rune's seeded generator."""

import argparse
import json
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from blake3 import blake3

from rune.harness import TARGETS
from rune.paint.build import build, unit
from rune.paint.capture import reference
from rune.paint.scene import pack


def compare(binary, directory, count):
    commands = {}
    for arch, runner in TARGETS:
        path = directory / arch
        build(unit(), arch, path)
        commands[arch] = [*runner, path]
    file = directory / "scene.json"
    kinds = Counter()
    pixels = 0
    for seed in range(count):
        expected = subprocess.check_output(
            [binary, "--seed", str(seed), "--save", file], text=True, timeout=10
        ).strip()
        scene = json.loads(file.read_bytes())
        pixels += scene["width"] * scene["height"]
        kinds.update(int(p["params"][1]) for p in scene["primitives"])
        data = pack(scene)
        for arch, command in commands.items():
            rgba = subprocess.check_output(command, input=data, timeout=10)
            actual = "blake3=" + blake3(rgba).hexdigest()
            if actual != expected or len(rgba) != 4 * scene["width"] * scene["height"]:
                raise AssertionError((arch, seed, expected, actual))
    print(
        f"Rune seeds 0 through {count - 1}, {pixels} pixels per target on {', '.join(commands)}"
    )
    print("Primitive counts by kind", dict(sorted(kinds.items())))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    cli.add_argument("--count", type=int, default=256)
    args = cli.parse_args()
    if not 1 <= args.count <= 65536:
        cli.error("count must be between 1 and 65536")
    with tempfile.TemporaryDirectory() as tmp:
        compare(
            reference(args.source, args.target_dir.resolve()), Path(tmp), args.count
        )
