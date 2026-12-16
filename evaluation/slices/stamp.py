"""Compare prefix search with per-argument stamps for distinct adjacent bytes."""
import shutil

from evaluation.arithmetic.run import main
from .run import HERE, controls

TASK = "bigrams"
NAMES = [form+"."+ext for form in ("slice", "stamp") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=(TASK,), names=NAMES, study="stamp")


def sources(folder, task):
    for name in NAMES:
        shutil.copyfile(HERE / task / name, folder / name)


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=controls)
