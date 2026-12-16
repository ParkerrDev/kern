"""Compare shared indices and bit-parallel stripes on the field edit cases."""
import shutil
from pathlib import Path
from evaluation.arithmetic.run import main
from evaluation.diagonal.run import TASK, controls

HERE = Path(__file__).parent
NAMES = [form+"."+ext for form in ("test", "stripe") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=(TASK,), names=NAMES, study="stripes")


def sources(folder, task):
    for name in NAMES:
        root = HERE.parent / "shared" if name.startswith("test.") else HERE
        shutil.copyfile(root / name, folder / name)


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=lambda task: controls())
