"""Compare edit-distance rows with a stored or carried left neighbor."""
from itertools import product
from pathlib import Path

from evaluation.centers import run as paired
from evaluation.field.cases import answer, fixtures

HERE = Path(__file__).parent
TASK = "edit"
NAMES = [name + "." + ext for name in ("table", "held") for ext in ("kn", "c", "go")]


def schedule(session, size, block):
    return paired.schedule(session, size, block, NAMES, "diagonal")


def controls():
    yield [], 0
    for text, value in fixtures(TASK):
        yield [text], value
    for n in range(11):
        texts = ["".join(s) for s in product("ab", repeat=n)]
        yield texts, sum(answer(TASK, t) for t in texts)
    for text in ("a"*256, "ab"*128, "a"*128+"b"*128, "abc"*85):
        yield [text], answer(TASK, text)


if __name__ == "__main__":
    paired.run(__doc__, HERE, NAMES, TASK, controls(), schedule)
