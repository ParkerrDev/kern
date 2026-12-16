"""Check 144 old and new x86-64 images against the same 80 inputs per task."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from evaluation.arguments.run import compact
from evaluation.field.cases import TASKS, fixtures
from evaluation.field.run import source, validate
from evaluation.renewal.cases import fresh, program


def check(folder, prior):
    for task in TASKS:
        args, replies = zip(*(fixtures(task) + fresh(task)), strict=True)
        for variant, text in (("field", source(task, "Metal").read_text()),
                              ("compact", compact(task)), ("renewal", program(task, "Metal"))):
            src = folder / "in.kn"
            src.write_text(text)
            images = []
            for compiler in (prior, "./metal"):
                exe = folder / "out"
                subprocess.run([compiler, "build", src, "--opt", "--io", "--map", "-o", exe],
                               check=True, timeout=20)
                validate(exe, args, sum(replies))
                images.append(exe.read_bytes())
            if images[0] != images[1]:
                print(task, variant, len(images[1]) - len(images[0]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prior", type=Path, required=True)
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        check(Path(tmp), parser.parse_args().prior)
