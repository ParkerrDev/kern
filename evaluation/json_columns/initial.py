"""Replay the decoder before grouping the URI and HTML stores."""
from subprocess import run as launch

from evaluation.json_columns import blocks, decode, run


def trial(work, blood, seed, source, compiler):
    if source is None:
        original = work/"packed.kn"
        source = work/"initial.kn"
        run.restore(original, blocks.REVISION, blocks.SOURCE_SHA)
        launch(["patch", "--batch", "-o", source, original, run.HERE/"initial.patch"], check=True)
    return decode.trial(work, blood, seed, source, compiler, "initial")


if __name__ == "__main__":
    run.main(__doc__, trial, series="initial")
