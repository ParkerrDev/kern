"""Link the checked Lights example to a Linux GTK window."""
from pathlib import Path
import shlex
import subprocess
import tempfile

from native.desktop.build import ROOT, module_object

HERE = Path(__file__).resolve().parent
SPEC = HERE / "spec.kn"
LIBRARIES = ("layout/layout", "motion/spring", "controls/control", "paint/paint",
             "a11y/a11y", "hello/view")


def compose(work, entry=None):
    path = work / "lights.kn"
    sources = [(HERE.parent / (name+".kn")).read_bytes() for name in LIBRARIES]
    sources.append((HERE / "main.kn").read_bytes() if entry is None else entry.encode())
    path.write_bytes(b"\n".join(sources))
    return path


def main():
    destination = ROOT / "build/rune-hello"
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "gtk4"], text=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        work = Path(tmp)
        obj, arity = module_object(work, compose(work), SPEC, "x86_64", "linux")
        if arity != 7:
            raise ValueError("expected seven arguments to the scene")
        stage = work / "hello"
        subprocess.run(["clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        HERE / "host.c", obj, *shlex.split(flags), "-lm", "-o", stage], check=True)
        stage.replace(destination)
    print(destination.relative_to(ROOT))


if __name__ == "__main__":
    main()
