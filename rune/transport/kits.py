"""Stage interactive playback programs with the matching cache decoders."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build
from rune import bundle
from rune.playback import kits

from .build import HERE, compile_task, source


def stage(output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        work = Path(folder)
        root = work / "kits"
        kits.stage(root)
        path = root / "control.kn"
        path.write_text(source())
        modules = {cpu: build.module(work, path, cpu)[0] for cpu in build.CPUS}
        for target, (cpu, system) in build.TARGETS.items():
            name = "control.exe" if system == "windows" else "control"
            program = root / target / name
            compile_task(program, target)
            compile_task(work / name, target)
            data = program.read_bytes()
            bundle.check_target(data, target)
            if data != (work / name).read_bytes() or data.count(modules[cpu]) != 1:
                raise ValueError(f"nonreproducible control build on {target}")
            print(target, "control", bundle.digest(data), flush=True)
        root.rename(output)


def archive(root, dest):
    files = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }
    files.update(kits.reader_files())
    for name in (
        "protocol.py",
        "cases.py",
        "reference.json",
        "replay.py",
        "player.py",
        "__main__.py",
    ):
        files["rune/transport/" + name] = (HERE / name).read_bytes()
    files["README.md"] = (HERE / "offline.md").read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{bundle.digest(data)}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    bundle.write(dest, files, ("playback", "control"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, required=True)
    cli.add_argument("--archive", type=Path)
    args = cli.parse_args()
    stage(args.o)
    if args.archive:
        archive(args.o, args.archive)
