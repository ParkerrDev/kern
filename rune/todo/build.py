"""Link the stateful Linux Todo application without publishing a kit."""
import tempfile
from pathlib import Path

from native.desktop.build import ROOT
from rune.todo.app import build, replay


def main():
    target = ROOT / "build/rune-todo"
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp)
        folder = work / "todo"
        build.stage(work, folder, "x86_64", "linux", *build.checked_task(work, "x86_64"))
        replay.replay(folder)
        (folder / "todo").replace(target)
    print(target.relative_to(ROOT))


if __name__ == "__main__":
    main()
