"""Replay complete blurred layers and check composition with the map planner."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import TARGETS
from rune.paint.blur_cases import cases
from rune.paint.build import build, unit
from rune.paint.kits import filters
from rune.paint.replay import replay_blur
from rune.paint.scene import pack
from rune.paint.scenes import ZERO, _paint
from rune.paint.test_coverage import execute


def mapped_layers(cmd):
    scene, pixels = cases()["blur-impulse"]
    start, ink, end = scene["primitives"]
    identity = dict(start, params=[0, 8, 1.25, 3], border=[1, 0, 0, 1])
    for cpu in (True, False):
        for mode, layer in [
            ("affine", identity),
            ("perspective", dict(identity, params=[0, 8, 1.25, 5], fill=[0, 0, 1, 1])),
        ]:
            frame = dict(scene, primitives=[layer, ink, end])
            execute(cmd, pack(frame, cpu=cpu), pixels, (cpu, mode))
    # The first child is offscreen. Its source must survive both backing
    # surfaces until the outer blur can sample it inside the viewport.
    edge, target = cases()["blur-outside"]
    start, ink, end = edge["primitives"]
    inner = _paint(
        8,
        (-4, 0, 5, 8),
        params=(0, 0, 0),
        fill=(0, 0, 0, 1),
        border=ZERO,
        clip=(-4, 0, 1, 8),
    )
    layered = dict(edge, primitives=[start, inner, ink, end, end])
    execute(cmd, pack(layered), target, "offscreen child")
    hidden = dict(start, fill=ZERO)
    sibling = dict(edge, primitives=[hidden, ink, end, start, ink, end])
    execute(cmd, pack(sibling), target, "hidden sibling")


def test_layer_blur():
    packet = filters()
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            exe = Path(tmp) / "paint"
            build(unit(), arch, exe)
            cmd = [*runner, exe]
            checks = replay_blur(cmd, packet)
            mapped_layers(cmd)
            print(arch, checks)


if __name__ == "__main__":
    test_layer_blur()
