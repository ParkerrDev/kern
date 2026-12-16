"""Compare two equivalent loops for each of four numeric tasks."""
from pathlib import Path
import shutil

from evaluation.arguments.run import compact
from evaluation.arithmetic.run import main
from evaluation.field.cases import fixtures
from evaluation.field.run import source

HERE = Path(__file__).parent
TASKS = ("window", "smoothing", "luhn", "collatz")
DESIGN = dict(tasks=TASKS, study="digits")


def sources(folder, task):
    (folder / "base.kn").write_text(compact(task))
    for ext, lang in (("c", "C"), ("go", "Go")):
        shutil.copyfile(source(task, lang), folder / ("base."+ext))
    for ext in ("kn", "c", "go"):
        shutil.copyfile(HERE / task / ("fast."+ext), folder / ("fast."+ext))


def checks(task):
    yield [], 0
    for text, value in fixtures(task):
        yield [text], value


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=checks)
