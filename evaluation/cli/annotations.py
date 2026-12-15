"""Measure the released scanner on 16 reserved CLDR annotation searches."""
from pathlib import Path

from evaluation.cli import catalog, packed
from evaluation.cli.annotation_inputs import JOBS, commands, inputs

ARCHIVE = Path("bench/cli-annotations.json")
NAMES = catalog.NAMES
REVISION = packed.REVISION
PINS = {
    "compiler_image": "8c24594fec07ad5c19613ff5b6fb1fe378548e31858609de74eb93776c5d7b27",
    "sources": "b719501d5fe61b313b5e3cd4fadccc33dd9f9b4b9dd0974af8934c0a3125fc7c",
    "binaries": "08beb516c4d9db972f246b8d2880caf40299fd33defe1434591b8aface335a54",
    "inputs": "8c9f8a763bef26997c4edf8b22696b4217f1907fcaaf18cea90a1e09150234f9",
    "fixture": "668733febb1a4638f42a07ff55c015b33550a78b016d91d457563ebdc307e148",
    "commands": "e081746946499ddeecaff957a8855756b350925017bc9a36cabc486e56a4dc17"
}
study = catalog.Catalog(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    return catalog.export(study)


if __name__ == "__main__":
    study.run(__doc__)
