"""Link the checked Lights example to a Linux GTK window."""
import shutil
import tempfile
from pathlib import Path

from native.desktop.build import ROOT, module_object

from .linux_link import link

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


def prepare(work, cpu):
    work.mkdir(parents=True, exist_ok=True)
    _, arity = module_object(work, compose(work), SPEC, cpu, "linux", fast_crc=True)
    if arity != 7:
        raise ValueError("expected seven arguments to the scene")
    for name in ("host.c", "scene.h", "selftest.h"):
        shutil.copyfile(HERE / name, work / name)
    shutil.copyfile(HERE / "linux_link.py", work / "link.py")


def main():
    destination = ROOT / "build/rune-hello"
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        work = Path(tmp)
        prepare(work, "x86_64")
        link(work, destination)
    print(destination.relative_to(ROOT))


if __name__ == "__main__":
    main()
