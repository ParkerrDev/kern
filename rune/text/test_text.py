"""Check Rune DisplayMap byte offsets against fixed vectors on both Kern targets."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from rune.harness import programs

LIMIT = 2**63 - 1
LOW = -(2**63)


def vectors():
    # Rune's a\x00b -> aNULb replacement, in mode order. A partial selection
    # of model bytes 2..4 includes the whole visible replacement, 1..4.
    yield (6, 1, 5, 3), (
        (0, 1, 1, 1, 1, 4, 5),
        (0, 1, 4, 4, 4, 4, 5),
        (0, 1, 1, 1, 5, 6),
        (0, 1, 5, 5, 5, 6),
        (0, 1, 1, 5, 5, 6),
        (0, 1, 1, 1, 5, 6),
    )
    # A hidden marker at 1..3. Both keyboard directions land after it.
    yield (5, 1, 3, 0), (
        (0, 1, 1, 1, 2, 3),
        (0, 1, 1, 1, 2, 3),
        (0, 1, 4, 5),
        (0, 3, 4, 5),
        (0, 3, 4, 5),
        (0, 3, 4, 5),
    )
    # A three-byte IME insertion between 'a' and 'b'.
    yield (2, 1, 1, 3), (
        (0, 1, 5),
        (0, 4, 5),
        (0, 1, 1, 1, 1, 2),
        (0, 1, 1, 1, 1, 2),
        (0, 1, 1, 1, 1, 2),
        (0, 1, 1, 1, 1, 2),
    )
    # An even width makes the nearest-edge tie at display byte 1 observable.
    yield (4, 0, 4, 2), (
        (0, 0, 0, 0, 2),
        (0, 2, 2, 2, 2),
        (0, 0, 4),
        (0, 4, 4),
        (0, 4, 4),
        (0, 0, 4),
    )


def cases():
    for span, modes in vectors():
        for mode, row in enumerate(modes):
            for p, expected in enumerate(row):
                yield (*span, p, mode), expected
            yield (*span, LIMIT, mode), row[-1]

    for mode in range(6):
        yield (0, 0, 0, 0, 0, mode), 0
        yield (LIMIT, LIMIT, LIMIT, 0, LIMIT, mode), LIMIT
        yield (LIMIT, 0, 0, 1, 0, mode), -1
    yield (LIMIT, 0, LIMIT, LIMIT, LIMIT // 2, 4), 0
    yield (LIMIT, 0, LIMIT, LIMIT, LIMIT // 2 + 1, 4), LIMIT
    yield (LIMIT, 1, LIMIT, LIMIT - 1, LIMIT // 2 + 1, 4), LIMIT
    for index in range(6):
        for bad in (LOW, -1):
            args = [6, 1, 5, 3, 1, 0]
            args[index] = bad
            yield tuple(args), -1
    for args in ((6, 5, 1, 3, 1, 0), (6, 1, 7, 3, 1, 0), (6, 1, 5, 3, 1, 6)):
        yield args, -1


def chained(mapped):
    # Editing from the right keeps each earlier span in its original coordinates.
    examples = (
        ("**bold** and ~~strike~~", [(0, 2, 0), (6, 8, 0), (13, 15, 0), (21, 23, 0)],
         (0, 3, 4, 5, 6, 9, 10, 11, 12, 13, 16, 17, 18, 19, 20, 21),
         (2, 3, 4, 5, 8, 9, 10, 11, 12, 15, 16, 17, 18, 19, 20, 23)),
        ("hé🙂**ok**", [(1, 3, 0), (7, 9, 0), (11, 13, 0)],
         (0, 1, 4, 5, 6, 7, 10, 11), (0, 3, 4, 5, 6, 9, 10, 13)),
        (r"\x0d\x0a", [(0, 4, 2), (4, 8, 2)], (0, 0, 4, 4, 8), (0, 4, 4, 8, 8)),
    )
    for model, edits, leading, trailing in examples:
        size = len(model.encode())
        spans = []
        for a, b, w in reversed(edits):
            spans.append((size, a, b, w))
            size += w - (b - a)
        for mode, row in enumerate((leading, trailing), start=2):
            for display, expected in enumerate(row):
                pos = display
                for span in reversed(spans):
                    pos = mapped(*span, pos, mode)
                yield (model, mode, display), pos, expected
                if all(w == 0 for _, _, w in edits):
                    for span in spans:
                        pos = mapped(*span, pos, 0)
                    yield (model, "round trip", mode, display), pos, display


def test_text():
    for program in programs(HERE / "offsets.kn"):
        count = 0
        for args, expected in cases():
            actual = program.value(*args)
            if actual != expected:
                raise AssertionError(
                    f"{program.arch} display_offset{args} expected {expected}, got {actual}"
                )
            count += 1
        for key, actual, expected in chained(program.value):
            if actual != expected:
                raise AssertionError(f"{program.arch} {key} expected {expected}, got {actual}")
            count += 1
        print(f"{program.arch} text passed {count} offset checks")


if __name__ == "__main__":
    test_text()
