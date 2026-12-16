"""Measure ordinary and column-relative distances with the five field phases."""
import shutil

from evaluation.arithmetic.run import main
from .run import HERE, TASK, controls

NAMES = [form+"."+ext for form in ("held", "column") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=(TASK,), names=NAMES, study="column")


def sources(folder, task):
    for name in NAMES:
        shutil.copyfile(HERE / name, folder / name)


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=lambda task: controls())
