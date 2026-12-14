"""Pair the Linux application's bridge with the scalar version of the same module."""
import argparse
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from native.desktop.build import CPUS, assemble_bridge

HERE = Path(__file__).resolve().parent


def prepare(root, cpu):
    app = root / f"{cpu}-linux"
    module = (app / "module.kpm").read_bytes()
    magic, machine, arity, entry, length = struct.unpack_from("<4sIIIQ", module)
    if (magic, machine, arity, length) != (b"KPM1", CPUS[cpu], 7, len(module)):
        raise ValueError("unexpected application module")
    work = root / "measure" / app.name
    work.mkdir(parents=True, exist_ok=True)
    for path in ("time.c", "run.py"):
        shutil.copyfile(HERE / path, work / path)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        base = Path(tmp)
        (base / "module.kpm").write_bytes(module)
        obj = assemble_bridge(base, cpu, "linux", arity, length, entry, False)
        subprocess.run(["llvm-objcopy", "--redefine-sym", "kern_run=scalar_run", obj,
                        work / "scalar.o"], check=True)
    for name in (work / "scalar.o", app / "bridge.o"):
        if name.read_bytes().count(module) != 1:
            raise ValueError("bridge inputs disagree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    args = parser.parse_args()
    for cpu in CPUS:
        prepare(args.kits.resolve(), cpu)
