"""Compare the Kern renderer with complete scenes from Rune's seeded generator."""

import argparse
import json
import subprocess
import tempfile
from collections import Counter
from pathlib import Path
from random import Random

from blake3 import blake3

from rune.harness import TARGETS
from rune.paint.build import build, unit
from rune.paint.capture import reference
from rune.paint.scene import pack
from rune.paint.scenes import ZERO, _paint


def layered(scene, seed):
    """Rotate the outer mode every three seeds so each mode sees each depth."""
    rng = Random(seed)
    w, h = scene["width"], scene["height"]
    clip = (0, 0, w, h)
    opening = []
    closing = []
    for level in range(1 + seed % 3):
        mode = (0, 3, 5)[(seed // 3 + level) % 3]
        alpha = rng.randint(5, 8) / 8
        params = (rng.randrange(2), 0, mode)
        if mode == 0:
            angle = rng.choice((-1, 1)) * rng.randint(1, 24) / 32
            turn = (angle, w / 2 + rng.randint(-8, 8), h / 2 + rng.randint(-8, 8))
            scope = _paint(
                8,
                ZERO,
                params=params,
                clip=clip,
                border=ZERO,
                fill=(0, 0, 0, alpha),
                turn=turn,
            )
        else:
            shear = rng.randint(-8, 8) / 32
            matrix = (rng.randint(12, 20) / 16, shear, -shear, rng.randint(12, 20) / 16)
            offset = (rng.randint(-32, 32) / 4, rng.randint(-32, 32) / 4, 0, 0)
            slope = rng.choice((-1, 1)) * rng.randint(1, 4) / 1024
            fill = (slope, -slope, 1, alpha) if mode == 5 else (0, 0, 0, alpha)
            scope = _paint(
                8, ZERO, params=params, clip=clip, border=matrix, uv=offset, fill=fill
            )
        end = _paint(9, ZERO, params=(0, 0, 0), clip=clip, fill=ZERO, border=ZERO)
        node = len(scene["primitives"]) + level + 1
        opening.append(dict(scope, source="layer", node=node))
        closing.append(dict(end, source="layer", node=node))
    return dict(scene, primitives=[*opening, *scene["primitives"], *reversed(closing)])


def compare(binary, directory, count, layers=False):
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
        if layers:
            scene = layered(scene, seed)
            file.write_text(json.dumps(scene, allow_nan=False))
            expected = subprocess.check_output(
                [binary, "--scene", file], text=True, timeout=10
            ).strip()
        pixels += scene["width"] * scene["height"]
        kinds.update(int(p["params"][1]) for p in scene["primitives"])
        data = pack(scene)
        for arch, command in commands.items():
            rgba = subprocess.check_output(command, input=data, timeout=10)
            actual = "blake3=" + blake3(rgba).hexdigest()
            if actual != expected or len(rgba) != 4 * scene["width"] * scene["height"]:
                raise AssertionError((arch, seed, expected, actual))
    label = "Layered Rune seeds" if layers else "Rune seeds"
    print(
        f"{label} 0 through {count - 1}, {pixels} pixels per target on {', '.join(commands)}"
    )
    print("Primitive counts by kind", dict(sorted(kinds.items())))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    cli.add_argument("--count", type=int, default=256)
    cli.add_argument(
        "--layers",
        action="store_true",
        help="wrap each seed in one to three transformed layers",
    )
    args = cli.parse_args()
    if not 1 <= args.count <= 65536:
        cli.error("count must be between 1 and 65536")
    with tempfile.TemporaryDirectory() as tmp:
        compare(
            reference(args.source, args.target_dir.resolve()),
            Path(tmp),
            args.count,
            args.layers,
        )
