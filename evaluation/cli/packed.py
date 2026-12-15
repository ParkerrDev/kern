"""Recheck all 34 known Unicode searches together after packing the shared index."""
from pathlib import Path

from evaluation.cli import catalog, indexed, phrases

ARCHIVE = Path("bench/cli-packed.json")
NAMES = catalog.NAMES
REVISION = "5d19886434fa06d1d5a2ede5fae3583c00fe9c2c"
PINS = {
    "compiler_image": "8c24594fec07ad5c19613ff5b6fb1fe378548e31858609de74eb93776c5d7b27",
    "sources": "b719501d5fe61b313b5e3cd4fadccc33dd9f9b4b9dd0974af8934c0a3125fc7c",
    "binaries": "08beb516c4d9db972f246b8d2880caf40299fd33defe1434591b8aface335a54",
    "inputs": "d5b04d25b8f5cce52e3f791097f943d83e15b3c4da31670a2f41ceb9915826b0",
    "fixture": "888fc26e8143b1e1f7cb9d1b361f724f3435bf18499e1261e9e95c137e59ef80",
    "commands": "32d0fc4bed5feadc42a5a518eeb09cf0963340e4fe28ba60bdfb97aa8515486c"
}
JOBS = {**catalog.JOBS, **{key: (file, len(words)) for key, (file, words) in indexed.JOBS.items()}}


def commands():
    return catalog.commands() | indexed.commands()


def inputs(root):
    files, expected = catalog.inputs(root)
    projects, matches = indexed.inputs(root)
    if files.keys() & projects.keys() or expected.keys() & matches.keys():
        raise ValueError("overlapping Unicode study keys")
    return files | projects, expected | matches


class Packed(phrases.Resampled, catalog.Catalog):
    # Five ranks per tail, at 1 / (40 * 306). Keep the unresolved
    # 10,000-draw result in the archive alongside the local estimate.
    local_draws = 61_200


study = Packed(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


def export():
    return catalog.export(study)


if __name__ == "__main__":
    study.run(__doc__)
