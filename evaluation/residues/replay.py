"""Rebuild every program and verify the peer outputs on expanded controls."""
from itertools import batched
import os
from pathlib import Path
import subprocess
import tempfile

from . import follow, run
from .summary import builds, read
from .test_residues import samples


def replay(folder, stem, task):
    data = read(1, stem)
    rows = samples(task)
    for name in run.NAMES:
        def compile_image(root):
            cmd, exe = (run.prepare(root, task, name) if stem == "run"
                        else follow.prepare(root, name))
            run.clean(exe)
            subprocess.run(cmd, check=True, timeout=60)
            return exe

        exe = compile_image(folder / "a")
        image, size = builds(data, task, name)[0]
        if name.endswith(".pmr"):
            other = compile_image(folder / "b")
            for binary in (exe, other):
                subprocess.run(["objcopy", "-O", "binary", "-j", ".text",
                                binary, binary.with_suffix(".text")], check=True)
                path = binary.parent.parent / "main.pmr"
                if str(path.relative_to(folder.parent)).encode() not in binary.read_bytes():
                    raise ValueError("missing source path")
            code = exe.with_suffix(".text").read_bytes()
            if not code or code != other.with_suffix(".text").read_bytes():
                raise ValueError(("different code", task, name))
        elif (run.digest(exe), exe.stat().st_size) != (image, size):
            raise ValueError(("image", task, name))
        for batch in batched(rows, 47):
            args, values = zip(*batch, strict=True)
            run.validate(exe, args, sum(values))
        print(stem, task, name, len(rows), flush=True)


if __name__ == "__main__":
    os.environ.update(run.ENV)
    for study, tasks in (("run", run.TASKS), ("jump", (follow.TASK,))):
        for task in tasks:
            with tempfile.TemporaryDirectory(dir="build") as tmp:
                replay(Path(tmp), study, task)
