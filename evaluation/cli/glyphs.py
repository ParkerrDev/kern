"""Retest the 16 CLDR annotation searches after changing the scanner."""
from dataclasses import replace
from pathlib import Path

from evaluation.cli import annotations as original

ARCHIVE = Path("bench/cli-glyphs.json")
NAMES = original.NAMES
JOBS = original.JOBS
commands = original.commands
REVISION = "accecc87d3bc6a9ce755b9ace20d1b087991ec66"
PINS = {**original.PINS,
        "compiler_image": "7b7f622c2fbc4b9f78414b6fcd5dd6c8b28afa48c76869fdfe1ff471c667daca",
        "sources": "6437d870af469fa6887b39b4dc085670e876fe4947747739f6b4565063aea093",
        "binaries": "4155b7dbab715af8db6a2a9b66927c43791552d44e68501b13383e11d53c1943",
}
study = replace(original.study, archive=ARCHIVE, revision=REVISION, pins=PINS)
checked = study.checked


def export():
    return original.catalog.export(study)


if __name__ == "__main__":
    study.run(__doc__)
