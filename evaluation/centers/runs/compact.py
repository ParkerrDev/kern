"""Compare the compact run loop with the stepping controls."""
from evaluation.arithmetic.run import main
from evaluation.renewal.cases import program
from .study import HERE, TASK, checks

NAMES = [form+"."+ext for form in ("steps", "short") for ext in ("kn", "c", "go")]
DESIGN = dict(tasks=(TASK,), names=NAMES, study="palindrome-short")


def sources(folder, task):
    for ext, lang in (("kn", "Metal"), ("c", "C"), ("go", "Go")):
        (folder / ("steps."+ext)).write_text(program(task, lang))
        (folder / ("short."+ext)).write_bytes((HERE / ("short."+ext)).read_bytes())


if __name__ == "__main__":
    main(__doc__, **DESIGN, prepare=sources, checks_for=checks)
