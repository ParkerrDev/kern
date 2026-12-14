"""Link the Linux Todo application without publishing a kit."""
import tempfile
from pathlib import Path

from native.desktop.build import ROOT
from rune.hello.linux_link import link
from rune.todo.kits import prepare


def main():
    target = ROOT / "build/rune-todo"
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp) / "todo"
        prepare(work, "x86_64", "linux")
        link(work, target)
    print(target.relative_to(ROOT))


if __name__ == "__main__":
    main()
