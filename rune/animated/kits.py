"""Stage independently replayable timing and GIF programs for six desktop targets."""

import argparse
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build

from .build import HERE, compile_task, source
from .cases import write_cases

PROGRAMS = ("timing", "gif")


def modules(work):
    expected = {}
    for name in PROGRAMS:
        task = work / f"{name}.kn"
        task.write_text(source(gif=name == "gif"))
        for cpu in build.CPUS:
            data, _, _ = build.module(work, task, cpu)
            expected[cpu, name] = data
    return expected


def prepare(folder, work, target, expected):
    cpu, system = build.TARGETS[target]
    folder.mkdir()
    for name in PROGRAMS:
        program = folder / (name + (".exe" if system == "windows" else ""))
        second = work / program.name
        for path in (program, second):
            compile_task(path, target, gif=name == "gif")
        image = program.read_bytes()
        if image != second.read_bytes():
            raise ValueError(f"nonreproducible build for {target}/{name}")
        if image.count(expected[cpu, name]) != 1:
            raise ValueError(f"changed embedded module for {target}/{name}")
        print(target, name, sha256(image).hexdigest(), flush=True)
    for path in (HERE / "replay.py", HERE / "protocol.py", work / "cases.json"):
        shutil.copyfile(path, folder / path.name)


def stage(output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(f"choose a new output directory, {output} already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        root = work / "kits"
        root.mkdir()
        write_cases(work / "cases.json")
        expected = modules(work)
        for target in build.TARGETS:
            prepare(root / target, work, target, expected)
        root.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, default=build.ROOT / "build/animated-kits")
    stage(cli.parse_args().o)
