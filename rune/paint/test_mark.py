"""Replay the Metal Lang website scenes on both Linux targets and optionally against Rune."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.harness import TARGETS
from rune.paint.build import ROOT, build, unit
from rune.paint.capture_coverage import verify_frame
from rune.paint.demo import SIZE, backdrop, images, scene
from rune.paint.scene import pack


def artwork():
    yield "paint", scene(slop=True)
    yield "transforms", scene(True, slop=True)
    yield "images", images(slop=True)
    yield "blur", scene(blurred=True, slop=True)
    yield "backdrop", backdrop(slop=True)


def test_mark(reference=None):
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        commands = {}
        for arch, runner in TARGETS:
            binary = directory / arch
            build(unit(), arch, binary)
            commands[arch] = [*runner, binary]
        for name, frame in artwork():
            base = ROOT / "docs" / ("metallang-" + name)
            packet = pack(frame)
            if packet != base.with_suffix(".krs").read_bytes():
                raise AssertionError((name, "published scene changed"))
            rgba = subprocess.check_output(
                ["magick", base.with_suffix(".png"), "-depth", "8", "rgba:-"], timeout=10
            )
            if len(rgba) != SIZE[0] * SIZE[1] * 4:
                raise AssertionError((name, "wrong frame size"))
            for arch, command in commands.items():
                if subprocess.check_output(command, input=packet, timeout=60) != rgba:
                    raise AssertionError((name, arch, "frame differs from published pixels"))
            if reference and name in {"paint", "transforms"}:
                path = directory / (name + ".json")
                path.write_text(json.dumps(frame, allow_nan=False))
                verify_frame(reference, path, rgba)
                print(name, "matches Rune")
            print(name, len(frame["primitives"]), "records replayed on", *commands)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reference", type=Path, help="path to the pinned rune-ref binary")
    test_mark(cli.parse_args().reference)
