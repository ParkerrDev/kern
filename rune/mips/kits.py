"""Build reproducible compact mip reducers with a standalone replay on each target."""

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build
from rune.mips.build import COMPACT, compile_mips, source
from rune.mips.capture import HERE, REFERENCE, REVISION, ROOT, cases
from rune.mips.replay import digest


def fixture():
    reference = json.loads(REFERENCE.read_bytes())
    inputs = {name: (w, h, rgba) for name, w, h, rgba in cases()}
    if reference["revision"] != REVISION or inputs.keys() != reference["cases"].keys():
        raise ValueError("recapture the Rune mip fixtures")
    pixels = bytearray()
    for name, spec in reference["cases"].items():
        w, h, rgba = inputs[name]
        if (w, h, digest(rgba)) != (
            spec["width"],
            spec["height"],
            spec["input_sha256"],
        ):
            raise ValueError(f"changed mip fixture {name}")
        pixels.extend(rgba)
    return pixels


def prepare(folder, target, pixels):
    cpu, system = build.TARGETS[target]
    folder.mkdir(parents=True)
    program = folder / ("mips.exe" if system == "windows" else "mips")
    task = folder / "mips.kn"
    task.write_text(source(COMPACT))
    compile_mips(program, target, COMPACT)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        work = Path(tmp)
        second = work / program.name
        compile_mips(second, target, COMPACT)
        image = program.read_bytes()
        if second.read_bytes() != image:
            raise ValueError(f"nonreproducible executable for {target}")
        module, _, _ = build.module(work, task, cpu)
        if image.count(module) != 1:
            raise ValueError(f"changed embedded module for {target}")

    (folder / "sources.rgba").write_bytes(pixels)
    for path in (
        REFERENCE,
        HERE / "protocol.py",
        HERE / "replay.py",
        HERE.parent / "LICENSE",
    ):
        shutil.copyfile(path, folder / path.name)
    kit = {
        "target": target,
        "module_sha256": digest(module),
        "files": {p.name: digest(p.read_bytes()) for p in sorted(folder.iterdir())},
    }
    (folder / "kit.json").write_text(json.dumps(kit, indent=2) + "\n")
    return kit["module_sha256"]


def stage(output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(f"choose a new output directory, {output} already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    pixels = fixture()
    with TemporaryDirectory(dir=output.parent) as tmp:
        root = Path(tmp) / "kits"
        modules = {}
        for target, (cpu, _) in build.TARGETS.items():
            checksum = prepare(root / target, target, pixels)
            if checksum != modules.setdefault(cpu, checksum):
                raise ValueError(f"platforms disagree on the {cpu} Kern module")
            print(target, checksum, flush=True)
        root.rename(output)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, default=ROOT / "build/mip-kits")
    stage(cli.parse_args().o)
