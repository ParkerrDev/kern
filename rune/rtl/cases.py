"""Synthetic probes. No text or face selection comes from the session."""
from itertools import product
from random import Random

from rune.rtl.capture import HERE

BASES = "".join(chr(i) for i in (*range(0x621, 0x63b), *range(0x641, 0x64b)))
MARKS = "".join(map(chr, range(0x64b, 0x653)))
CONTROLS = "\u200c\u200d"
SAMPLES = [
    "(سَلام) ١٢", "«بِسْم»", "رَا", "لا", "بلا", "لإ", "اللّه", "تْبكَ", "رجع 12",
    "س[ت٣]س", "بَ\u200dبِ", "ز\u200cا", "ب\u200cه", "ل\u200dا", "ل\u200cا",
    "{بل} ‹بت›", "ب١(٢)3", "1[2]3", "ب (س) 12", "<س>", "بَبِبُ",
]
FALLBACK = {
    1: ["A", "אב", "پ", "ـ", "ـب", "ب≤ب", "ب\nب", "ب\u2067ب\u2069", "ب😀", "ب\u200bب"],
    2: ["∝", "∫", "∈", "⟮", "⦸"],
    3: ["بَّ", "سِّ", "ب\u200c\u200dب", "ب\u200dَ", "ا\u0654", "ب\u0670"],
}


def mirrors():
    pairs = []
    for line in (HERE/"data.kn").read_text().split("list rt_mirror0 {")[1].splitlines():
        if line.startswith("  "):
            pairs.extend(divmod(int(n), 2097152) for n in line.split())
    assert len(pairs) == 554 and sum(target != 0 for _, target in pairs) == 428
    return pairs


def groups(stress):
    yield "base", [(a, 0, 16) for a in BASES]
    yield "pairs", [(a+b, 0, 16) for a, b in product(BASES, repeat=2)]
    yield "marks", [(a+m+b, 2, 19) for a, m, b in product(BASES, MARKS, BASES)]
    yield "controls", [(a+t+b, 2, 13) for a, t, b in product(BASES, CONTROLS, BASES)]
    yield "edges", [(s, d, 16) for t, a, d in product(CONTROLS, BASES, range(3))
                    for s in (t+a, a+t)]
    yield "layout", list(product(SAMPLES, range(3), (1, 16, 37, 1024)))
    yield "mirrors", [(chr(c), d, 16) for c, _ in mirrors() for d in (1, 2)]
    if stress:
        yield "triples", [("".join(s), 2, 16) for s in product(BASES, repeat=3)]
        rng = Random(2723)
        chars = BASES+"()[]{}<>«»‹›123١٢٣ "
        yield "mixed", [("".join(rng.choice(chars) for _ in range(rng.randint(1, 14))),
                         rng.randrange(3), rng.choice((11, 16, 22, 57))) for _ in range(3000)]
