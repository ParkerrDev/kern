"""Compare the first rewrite with alternate operand order and loop placement."""
import shutil

from evaluation.arithmetic.run import main
from .run import HERE, checks, sources

TASKS = ("smoothing", "luhn", "collatz")
NAMES = [form+"."+ext for form in ("fast", "local") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=TASKS, names=NAMES, study="digits-local")


def prepare(folder, task):
    sources(folder, task)
    for ext in ("kn", "c", "go"):
        shutil.copyfile(HERE / task / ("local."+ext), folder / ("local."+ext))


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=prepare, checks_for=checks)
