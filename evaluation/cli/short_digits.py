"""Replay the 28 threshold commands with one utility and two compiler builds."""
from pathlib import Path
import subprocess

from evaluation.cli import paired, thresholds

ARCHIVE = Path("bench/cli-short-digits.json")
BASE = "0bc74042a62dfa6d08173fdf29bb64a5128779f2"
PINS = {
    **{key: thresholds.PINS[key] for key in ("inputs", "fixture", "commands")},
    "sources": "d57a16b410d23d89bec611bfa4ee61402a9bc74f468f316d5dff5df248f57fcb",
    "compiler_image": "1c352ad6544eb0916c2ddc2971402f437c1c15878dd4ed473eacb17e9f45f601",
    "binaries": "ddd048a8331ecedfafe451e0934bba38981634ff3c8f72994235937aa379e66f",
}


class ShortDigits(paired.Study):
    def build(self, work, frozen):
        tools, pins, info = super().build(work, frozen)
        previous = frozen / "previous"
        source = frozen / "utilities/lfields.kn"
        pins[previous] = paired.digest(previous)
        exe = tools["previous"] = work / "previous"
        subprocess.run([previous, "build", source, *self.flags, "-o", exe], check=True)
        pins[exe] = paired.digest(exe)
        info["binaries"]["previous"] = [pins[exe], exe.stat().st_size]
        image = work / "previous.bin"
        subprocess.run(["objcopy", "-O", "binary", previous, image], check=True)
        info["sources"]["previous_image"] = paired.digest(image)
        return tools, pins, info


study = ShortDigits(ARCHIVE, BASE, PINS, "lfields", "bawk", thresholds.JOBS,
                    thresholds.commands, thresholds.inputs, thresholds.NAMES)


if __name__ == "__main__":
    study.run(__doc__)
