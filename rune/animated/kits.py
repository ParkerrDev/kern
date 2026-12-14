"""Stage independently replayable timing, GIF, APNG and WebP programs for six desktop targets."""

import argparse
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build
from rune.apng import build as apng
from rune.apng import cases as png_cases
from rune.webp import build as webp
from rune.webp import cases as webp_cases

from .build import HERE, compile_task, source
from .cases import write_cases

PROGRAMS = ("timing", "gif")


def sources():
    return {
        "webp": webp.source(),
        "gif": source(gif=True),
        "timing": source(),
        "apng": apng.source(),
        "png-disposal": apng.source(png_disposal=True),
    }


def modules(work):
    expected = {}
    for name, text in sources().items():
        task = work / f"{name}.kn"
        task.write_text(text)
        for cpu in build.CPUS:
            data, _, _ = build.module(work, task, cpu)
            expected[cpu, name] = data
    return expected


def prepare(folder, work, target, expected):
    cpu, system = build.TARGETS[target]
    folder.mkdir()
    for name in (*PROGRAMS, *png_cases.PROGRAMS, *webp_cases.PROGRAMS):
        program = folder / (name + (".exe" if system == "windows" else ""))
        second = work / program.name
        for path in (program, second):
            if name == "webp":
                webp.compile_task(path, target)
            elif name in png_cases.PROGRAMS:
                apng.compile_task(path, target, png_disposal=name == "png-disposal")
            else:
                compile_task(path, target, gif=name == "gif")
        image = program.read_bytes()
        if image != second.read_bytes():
            raise ValueError(f"nonreproducible build for {target}/{name}")
        if image.count(expected[cpu, name]) != 1:
            raise ValueError(f"changed embedded module for {target}/{name}")
        print(target, name, sha256(image).hexdigest(), flush=True)
    for path in (
        HERE / "replay.py",
        HERE / "protocol.py",
        work / "cases.json",
        apng.HERE / "replay_apng.py",
        work / "apng.json",
        webp.HERE / "replay_webp.py",
        work / "webp.json",
    ):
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
        png_cases.write_cases(work / "apng.json")
        webp_cases.write_cases(work / "webp.json")
        expected = modules(work)
        for target in build.TARGETS:
            prepare(root / target, work, target, expected)
        root.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, default=build.ROOT / "build/animated-kits")
    stage(cli.parse_args().o)
