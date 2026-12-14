"""Build one Lights kit per OS and CPU on Linux. Leave the GTK and AppKit link to the target."""
import argparse
import json
import shutil
import tempfile
from hashlib import sha256
from pathlib import Path

from native.desktop.build import CPUS, ROOT

from . import build as linux
from .macos import build as macos
from .windows import build as windows


def stage(root, cpu):
    unix = root / f"{cpu}-linux"
    apple = root / f"{cpu}-macos"
    win = root / f"{cpu}-windows"
    linux.prepare(unix, cpu)
    macos.prepare(apple, cpu)
    win.mkdir()
    windows.build(cpu, win / "Lights.exe")
    payload = (unix / "module.kpm").read_bytes()
    if (apple / "module.kpm").read_bytes() != payload or (win / "Lights.exe").read_bytes().count(payload) != 1:
        raise ValueError(f"different Kern code across systems for {cpu}")
    for folder in (unix, apple, win):
        shutil.copyfile(linux.HERE / "replay.py", folder / "replay.py")
        record = {
            "target": folder.name,
            "module_sha256": sha256(payload).hexdigest(),
            "source_sha256": sha256((unix / "lights.kn").read_bytes()).hexdigest(),
            "spec_sha256": sha256(linux.SPEC.read_bytes()).hexdigest(),
        }
        (folder / "kit.json").write_text(json.dumps(record, indent=2) + "\n")
        print(folder.name, record["module_sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, default=ROOT / "build/lights")
    args = parser.parse_args()
    if args.o.exists():
        parser.error(f"choose a new output directory, {args.o} already exists")
    with tempfile.TemporaryDirectory(dir=args.o.parent) as tmp:
        root = Path(tmp) / "kits"
        for cpu in CPUS:
            stage(root, cpu)
        root.rename(args.o)


if __name__ == "__main__":
    main()
