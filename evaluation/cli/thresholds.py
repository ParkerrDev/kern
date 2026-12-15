"""Replay all column pairs and compare eight additional threshold commands."""
from pathlib import Path

from evaluation.cli import field_pairs, paired

ARCHIVE = Path("bench/cli-thresholds.json")
REVISION = "f45b38f3277a8b454cdc9f0994360131d775642b"
NAMES = (*paired.NAMES, "Previous")
PINS = {
    "sources": "9e007311a17b69fe375f9f4a37115befe151c9c7da57795b6cccd91045857b08",
    "compiler_image": "cb760be9d0adfe037ea8be884316fadb063ae565be113b8d0e0a0a3d867f52ba",
    "binaries": "3c3f44f8415fb1790c8646c079ac07a0c4e7eca278527090010b0d0ed897189f",
    "inputs": "e346abe8ff96f5657913db0533413a7a6f9109ce34b68f88fcc22ad6492443a9",
    "fixture": "4fb11007f2f94e55d995bd6c54ab929d44b0402c210a556d7b21799e4a7f7363",
    "commands": "fffb0b8ce2a858814853d9014dac792c86e1397f7c9e9e832ed61fc4bd466f70"
}
JOBS = {
    **field_pairs.JOBS,
    "single": ("four", "above 1 45", "$1>45"),
    "late": ("twelve", "above 12 45", "$12>45"),
    "narrow": ("mixed", "above 21 9500 8 0", "$21>9500 && $8>0"),
    "broad": ("mixed", "above 8 -9500 21 0", "$8>-9500 && $21>0"),
    "stronger": ("four", "above 1 -50 4 10 4 45", "$1>-50 && $4>10 && $4>45"),
    "weaker": ("four", "above 4 40 4 20 1 -10", "$4>40 && $4>20 && $1>-10"),
    "apart": ("four", "above 1 -50 4 45 1 10", "$1>-50 && $4>45 && $1>10"),
    "run": ("decimal", "above 3 -0.75 3 0 3 1.5 3 10.25", "$3>-0.75 && $3>0 && $3>1.5 && $3>10.25"),
}


def commands():
    return field_pairs.commands(JOBS, NAMES)


def inputs(work):
    return field_pairs.inputs(work, JOBS)


study = field_pairs.WithPrevious(ARCHIVE, REVISION, PINS, "lfields", "bawk", JOBS, commands, inputs, NAMES)


if __name__ == "__main__":
    study.run(__doc__)
