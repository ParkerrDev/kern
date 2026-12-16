"""Rebuild both Metal images and both peers, then check individual answers."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.field.run import digest, validate
from evaluation.signals.test_signals import samples as corpus
from .offset import prepare, samples
from .run import TASK
from .summary import archive


def replay(folder, prior):
    prepare(folder, TASK)
    shutil.copyfile(folder / "fast.kn", folder / "prior.kn")
    rows = corpus(TASK) + samples("long")
    for name, item in archive("offset", 1)["programs"][TASK].items():
        exe = folder / (name+".bin")
        subprocess.run(command(folder / name, exe, prior), check=True, timeout=90)
        if digest(exe) != item["artifact"]:
            raise ValueError((name, "image drift"))
        for text, value in rows:
            validate(exe, [text], value)
        print(name, len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        replay(Path(tmp), args.prior)
