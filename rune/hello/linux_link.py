"""Link a checked Linux Lights module on the target CPU with local GTK 4."""
import shlex
import subprocess
import tempfile
from pathlib import Path


def link(work, destination):
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "gtk4"], text=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "lights"
        subprocess.run(["clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        work / "host.c", work / "bridge.o", *shlex.split(flags), "-lm",
                        "-o", stage], check=True)
        if stage.read_bytes().count((work / "module.kpm").read_bytes()) != 1:
            raise ValueError("link changed the checked Lights module")
        stage.replace(destination)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    link(root, root / "lights")
