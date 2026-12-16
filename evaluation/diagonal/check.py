"""Check individual answers and the Metal argument limit outside timing."""
import subprocess
import tempfile
from pathlib import Path

from evaluation.field.cases import answer
from evaluation.field.run import validate
from .run import HERE, controls


def check(work):
    for stem in ("table", "held"):
        exe = work / stem
        subprocess.run(["./metal", "build", HERE / (stem+".kn"), "--io", "--opt", "-o", exe],
                       check=True, timeout=30)
        for args, _ in controls():
            for text in args:
                validate(exe, [text], answer("edit", text))
        result = subprocess.run([exe, "a"*257], capture_output=True, timeout=5)
        if (result.returncode, result.stdout, result.stderr) != (
                2, b"", b"kern: task failed (I/O, range or overflow)\n"):
            raise ValueError((stem, result))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="build") as folder:
        check(Path(folder))
