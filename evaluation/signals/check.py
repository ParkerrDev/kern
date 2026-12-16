"""Rebuild all measured files and validate every individual digit string."""
from pathlib import Path
import subprocess
import tempfile

from evaluation.arithmetic.run import command
from evaluation.field.run import digest
from .run import TASKS, sources as original
from .summary import read
from .test_signals import samples
from .vector import sources


def check(work, task):
    prepare = sources if task == "variation" else original
    prepare(work, task)
    records = dict(read(1)["programs"][task])
    if task == "variation":
        records.update(read(1, "vector")["programs"][task])
    replay(work, task, records)


def replay(work, task, records):
    rows = samples(task)
    for name, record in records.items():
        src = work / name
        exe = work / (name+".bin")
        subprocess.run(command(src, exe), check=True, timeout=90)
        if digest(exe) != record["artifact"]:
            raise ValueError((task, name, "image drift"))
        for text, expected in rows:
            result = subprocess.run([exe, text], capture_output=True, check=True, timeout=10)
            if result.stdout != f"{expected}\n".encode() or result.stderr:
                raise ValueError((task, name, text, result))
        print(task, name, len(rows), flush=True)


if __name__ == "__main__":
    for task in TASKS:
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            check(Path(tmp), task)
