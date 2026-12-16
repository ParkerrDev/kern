"""Compare quadratic and bit-mask LIS on the field's decimal strings."""
from itertools import product
from pathlib import Path

from evaluation.centers import run as paired
from evaluation.field.cases import answer, fixtures

HERE = Path(__file__).parent
TASK = "lis"
NAMES = [name + "." + ext for name in ("scan", "mask") for ext in ("kn", "c", "go")]


def controls():
    yield [], 0
    for text, value in fixtures(TASK):
        yield [text], value
    for n in range(9):
        texts = ["".join(t) for t in product("059", repeat=n)]
        yield texts, sum(answer(TASK, t) for t in texts)
    for text in ("0"*256, "9"*256, "0123456789"*25+"012345", "9876543210"*25+"987654"):
        yield [text], answer(TASK, text)


def schedule(session, size, block):
    return paired.schedule(session, size, block, NAMES, "tails")


if __name__ == "__main__":
    paired.run(__doc__, HERE, NAMES, TASK, controls(), schedule)
