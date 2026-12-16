"""Add an explicit x86-64 SSE2 reduction to the variation comparison."""
import shutil

from evaluation.arithmetic.run import main
from .run import HERE, checks, sources as original

NAMES = ["control.kn", "control.c", "candidate.kn", "candidate.c", "candidate.go", "sse2.c"]
DESIGN = dict(tasks=("variation",), names=NAMES, study="signals-sse2")


def sources(folder, task):
    original(folder, task)
    shutil.copyfile(HERE / task / "sse2.c", folder / "sse2.c")


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=checks)
