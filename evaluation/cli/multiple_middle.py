"""Search multiple folded strings, emitting each selected line once."""
from pathlib import Path

from evaluation.cli import multi_inputs, phrases

JOBS = multi_inputs.ALL
RESERVED = multi_inputs.FRESH
inputs = multi_inputs.expanded


def commands():
    return multi_inputs.commands(JOBS)


ARCHIVE = Path("bench/cli-multiple-middle.json")
NAMES = phrases.NAMES
REVISION = "ccf5e3d1c920b35087f00e837ba6b50e76fb7297"
PINS = {
    "compiler_image": "812ff0567311b585f4f92553f29940b3b808eadf88c77870f315f2f26a979cd3",
    "sources": "fc7d8dd526607c73f269dad49ec54d7114944d74e68c9b4853fdbf99503651fa",
    "binaries": "ba00ed3bbc9ec2b9aefda5e3d438645e081af91088bde0222a4d5e43548b8a8f",
    "inputs": "dd0e9e323be3649ff7277e261a9cf0763062e0f61736d4dd6c17beeb246a35d9",
    "fixture": "883500a12c63bea3e4977d6b7782874e87ca17b470d943f0ec3fb8f172b3ee98",
    "commands": "4810da7cbfd70352b50e0495e8f9e553bb123451d18d2a13d65615e9bc482513"
}
study = phrases.Phrases(ARCHIVE, REVISION, PINS, "lgrep", "bgrep", JOBS, commands, inputs, names=NAMES)
checked = study.checked


if __name__ == "__main__":
    study.run(__doc__)
