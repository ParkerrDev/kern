"""Rebuild all six measured files and compare individual answers with csv.reader."""
from itertools import product
from pathlib import Path
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.field.cases import answer
from evaluation.field.run import digest
from .run import NAMES, TASK, checks, prepare


def records():
    fields = ("", "a", "012", '""', '"x,y"', '"a""b"')
    for n in range(1, 5):
        for parts in product(fields, repeat=n):
            text = ",".join(parts)
            if text:
                yield text, answer(TASK, text)
    for text in (","*256, '"'*256, '"' + ","*254 + '"', '"a,b",,"",', "a"*256):
        yield text, answer(TASK, text)
    for args, value in checks(TASK):
        if args:
            yield args[0], value


def replay(folder, items=None):
    prepare(folder, TASK)
    rows = list(records())
    for name in NAMES:
        exe = folder / (name+".bin")
        subprocess.run(command(folder / name, exe), timeout=90, check=True)
        if items and digest(exe) != items[name]["artifact"]:
            raise ValueError((name, "image drift"))
        for text, y in rows:
            p = subprocess.run([exe, text], capture_output=True, timeout=10, check=True)
            if p.stdout != f"{y}\n".encode() or p.stderr:
                raise ValueError((name, text, p.stdout, p.stderr))
        print(name, len(rows), flush=True)


if __name__ == "__main__":
    from .summary import load
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        replay(Path(tmp), load(1)["programs"][TASK])
