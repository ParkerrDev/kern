"""Compare stepping and maximal equal runs using all five field phases."""
from pathlib import Path
import shutil

from evaluation.arithmetic.run import main
from evaluation.centers.run import TASK, controls
from evaluation.renewal.cases import fresh, program

HERE = Path(__file__).parent
NAMES = [form+"."+ext for form in ("steps", "runs") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=(TASK,), names=NAMES, study="palindrome-runs")


def sources(folder, task):
    for ext, lang in (("kn", "Metal"), ("c", "C"), ("go", "Go")):
        (folder / ("steps."+ext)).write_text(program(task, lang))
        shutil.copyfile(HERE / ("runs."+ext), folder / ("runs."+ext))


def checks(task):
    yield from controls()
    for text, value in fresh(task):
        yield [text], value


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=checks)
