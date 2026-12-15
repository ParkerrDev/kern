"""Search multiple folded strings, emitting each selected line once."""
from pathlib import Path

from evaluation.cli import phrases
from evaluation.cli.multi_inputs import JOBS, commands, inputs

ARCHIVE = Path("bench/cli-multiple-before.json")
NAMES = phrases.NAMES
REVISION = "491528ca6aab90ed33f3e455a654b396b34408cf"
PINS = {
    "compiler_image": "b12003f34d10afaf3ed4641099c5cc60f3d8932cf3a8ba92819e582a19b99192",
    "sources": "9d18a8e5905788da44eb32898ab8a24f033b0957f7e26fe82b7b065db7222239",
    "binaries": "ab237ca9326e18f83cbae80480fcade402f6e03f5c6bc318a919802f31337daa",
    "inputs": "62f24a2fed2ce2244270775fbe1195d32669dc2e29a919fb4234133ffdc840bb",
    "fixture": "f2a86e0397cb237fe806212c30f2fe4214ac5e5fdf72afbc54601b39c8b28836",
    "commands": "7cd714aae0e58574692df85d2ee8c8994643708483b3cb05259026c15daa7222"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


if __name__ == "__main__":
    study.run(__doc__)
