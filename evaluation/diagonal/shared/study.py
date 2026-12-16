"""Compare column and shared byte indices on the field edit cases."""
import shutil
from pathlib import Path
from evaluation.arithmetic.run import main
from evaluation.diagonal.run import HERE, TASK, controls

NAMES = [form+"."+ext for form in ("column", "test") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=(TASK,), names=NAMES, study="sharedindex")


def sources(folder, task):
    for name in NAMES:
        root = HERE if name.startswith("column.") else Path(__file__).parent
        shutil.copyfile(root / name, folder / name)


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=lambda task: controls())
