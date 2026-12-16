"""Compare adjacent-byte reductions against the renewal programs."""
from pathlib import Path
import shutil

from evaluation.arithmetic.run import main
from evaluation.field.cases import fixtures
from evaluation.renewal.cases import fresh, program

HERE = Path(__file__).parent
TASKS = ("variation", "smoothing")
NAMES = [form+"."+ext for form in ("control", "candidate") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=TASKS, names=NAMES, study="signals")


def sources(folder, task):
    for ext, lang in (("kn", "Metal"), ("c", "C"), ("go", "Go")):
        (folder / ("control."+ext)).write_text(program(task, lang))
        shutil.copyfile(HERE / task / ("candidate."+ext), folder / ("candidate."+ext))


def checks(task):
    yield [], 0
    for text, value in [*fixtures(task), *fresh(task)]:
        yield [text], value
    yield ["", "0", "7", "99", ""], 0


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=checks)
