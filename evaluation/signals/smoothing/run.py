"""Compare two placements of the smoothing accumulator and the earlier controls."""
from pathlib import Path
import shutil

from evaluation.arithmetic.run import main
from evaluation.renewal.cases import program
from evaluation.signals.run import checks

HERE = Path(__file__).parent
TASK = "smoothing"
FORMS = ("shared", "inline")
MATCHED = [form+"."+ext for form in FORMS for ext in ("kn", "c", "go")]
PRIOR = ["shared.kn", "inline.kn", "candidate.kn", "control.kn", "control.c", "control.go"]


def design(prior):
    return dict(tasks=(TASK,), names=PRIOR if prior else MATCHED,
                study="signal-prior" if prior else "signal-matched")


def sources(folder, task):
    for name in MATCHED + ["candidate.kn"]:
        shutil.copyfile(HERE / name, folder / name)
    for ext, lang in (("kn", "Metal"), ("c", "C"), ("go", "Go")):
        (folder / ("control."+ext)).write_text(program(task, lang))


if __name__ == "__main__":
    main(__doc__, **design(False), prepare=sources, checks_for=checks)
