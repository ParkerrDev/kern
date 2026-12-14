"""Stage reproducible playback executables and offline probes for all desktop targets."""

import argparse
import json
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build
from rune import bundle

from .build import HERE, compile_task, source
from .cases import cases


def stage(output):
    output = output.absolute()
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as folder:
        work = Path(folder)
        root = work / "kits"
        root.mkdir()
        text = source()
        task = root / "playback.kn"
        task.write_text(text)
        probes = [
            [name, b64encode(packet).decode(), digest]
            for name, packet, digest in cases()
        ]
        (root / "cases.json").write_text(
            json.dumps(probes, separators=(",", ":")) + "\n"
        )
        (root / "replay.py").write_bytes((HERE / "replay.py").read_bytes())
        modules = {cpu: build.module(work, task, cpu)[0] for cpu in build.CPUS}
        for target, (cpu, system) in build.TARGETS.items():
            (root / target).mkdir()
            exe = "playback.exe" if system == "windows" else "playback"
            program = root / target / exe
            compile_task(program, target)
            compile_task(work / exe, target)
            data = program.read_bytes()
            bundle.check_target(data, target)
            if data != (work / exe).read_bytes() or data.count(modules[cpu]) != 1:
                raise ValueError(f"playback build differs on {target}")
            print(target, bundle.digest(data), flush=True)
        root.rename(output)


def reader_files():
    files = {}
    for name in (
        "animated/protocol.py",
        "mips/protocol.py",
        "mips/chain.py",
        "playback/__main__.py",
        "playback/protocol.py",
    ):
        files["rune/" + name] = (HERE.parent / name).read_bytes()
    files["simple.webp"] = (HERE.parent / "webp/fixtures/simple.webp").read_bytes()
    return files


def archive(root, destination):
    """Include the reader and a small example for offline use."""
    files = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }
    files.update(reader_files())
    files["README.md"] = (HERE / "offline.md").read_bytes()
    files["SHA256SUMS"] = "".join(
        f"{bundle.digest(data)}  {name}\n" for name, data in sorted(files.items())
    ).encode()
    bundle.write(destination, files, ("playback",))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, required=True)
    cli.add_argument("--archive", type=Path, help="also write an offline zip")
    args = cli.parse_args()
    stage(args.o)
    if args.archive:
        archive(args.o, args.archive)
