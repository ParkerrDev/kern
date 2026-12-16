"""Run the scan and slice versions of one string task in balanced blocks."""
from functools import partial
from itertools import product
from pathlib import Path
import sys
import tempfile

from evaluation.arguments.run import compact
from evaluation.centers import run as paired
from evaluation.field.cases import answer, fixtures
from evaluation.field.run import source

HERE = Path(__file__).parent
TASKS = ("common", "bigrams", "period", "border")
STUDIES = {t: (t, "slice") for t in TASKS}
STUDIES.update({t+"4": (t, "four") for t in ("period", "border")})


def names(form):
    return [name + "." + ext for name in ("scan", form) for ext in ("kn", "c", "go")]


def sources(task, form, folder):
    (folder / "scan.kn").write_text(compact(task))
    for ext, lang in (("c", "C"), ("go", "Go")):
        (folder / ("scan."+ext)).write_bytes(source(task, lang).read_bytes())
    for ext in ("kn", "c", "go"):
        name = form+"."+ext
        (folder / name).write_bytes((HERE / task / name).read_bytes())


def controls(task):
    yield [], 0
    for text, value in fixtures(task):
        yield [text], value
    for n in range(1, 12):
        texts = ["".join(t) for t in product("ab", repeat=n)]
        yield texts, sum(answer(task, t) for t in texts)
    for length in (15, 16, 17, 31, 32, 33, 63, 64, 65, 127, 128, 129, 255, 256):
        for text in ("a"*length, "a"*(length-1)+"b", ("abac"*64)[:length]):
            yield [text], answer(task, text)
    for width in (1, 2, 3, 4):
        text = "abcd"+"x"*20+"abcd"[:width]
        yield [text], answer(task, text)


def schedule(task, form):
    return partial(paired.schedule, names=names(form), study="slices/"+task)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in STUDIES:
        raise SystemExit("choose a task first from " + ", ".join(STUDIES))
    task, form = STUDIES[sys.argv.pop(1)]
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        sources(task, form, Path(tmp))
        paired.run(__doc__, Path(tmp), names(form), task, controls(task), schedule(task, form))
