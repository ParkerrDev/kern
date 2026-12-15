"""Recheck the earlier 22 searches with the same build used on the character catalog."""
from dataclasses import replace
from pathlib import Path

from evaluation.cli import indexed as original

ARCHIVE = Path("bench/cli-survey.json")
NAMES = original.NAMES
JOBS = original.JOBS
RESERVED = original.RESERVED
commands = original.commands
REVISION = "8de9f6c31fbe49a3f384078b0888f4ee769144e6"
PINS = {**original.PINS,
        "compiler_image": "8c24594fec07ad5c19613ff5b6fb1fe378548e31858609de74eb93776c5d7b27",
        "sources": "e47ea86f2204e2c0d1ddd06cb488dadd23789737393d389ed5321891f7b11dca",
        "binaries": "1b0377330190b63cd6e7f4f7a33672b7c77484e52997a580285b95f28d4e6f33",
}
study = replace(original.study, archive=ARCHIVE, revision=REVISION, pins=PINS)
checked = study.checked


def export():
    return original.export(study)


if __name__ == "__main__":
    study.run(__doc__)
