"""Mixed Latin and Arabic samples. The Rust probes always see the original text."""
from random import Random
from string import ascii_letters
from unicodedata import normalize

from rune.rtl_nav.cases import traces

LETTERS = [chr(c) for c in range(192, 384) if c not in (215, 247, 329)]
PAIRS = [normalize("NFD", c) for c in LETTERS if normalize("NFD", c) != c]
MARKS = [c+m for c in ascii_letters for m in ("\u0300", "\u0301")]
TEXTS = [
    "ب j\u0301 ĵ", "ب café.txt", "ب cafe\u0301.txt", "سَلام ÁV.Ö", "سَلام A\u0301V.O\u0308",
    "ب x\u0301", "x\u0301\r\n\r\nبِ q\u0300", "ت Žluť", "أ Āñ.ø", "س ÇĞ/ß",
    "x\u0301بb\u0300", "ب\u200dب Crème", "لإ ĄŁ\u2028V\u0301", "ب To\u0308\nŒ",
    "ب e\u0301/e\u0301", "ب É\r\nX\u0300\u2029ب", "A\u030a/ب ١٢", "Å\n\nسَ\r",
    "ب X\u0301Y", "d\u0301A ب", "q\u0301 x\u0300 ب", "ب ń/o\u030b", "ص naïve",
]


def inventory():
    composed = [normalize("NFC", s) for s in MARKS if len(normalize("NFC", s)) == 1]
    for s in dict.fromkeys(LETTERS+PAIRS+MARKS+composed):
        yield s, 0, 128, 16, 9
        yield "ب "+s+"V\r\nت", 2, 25, 17, 13


def seeded():
    rng = Random(4431)
    parts = LETTERS+PAIRS+MARKS
    for _ in range(200):
        word = rng.choice(parts)+rng.choice(["V", "To", ".", " ", "/", ""])+rng.choice(parts)
        a, b = rng.choice(["ب", "سَلام", "ب\u200cب", "١٢ب", "تَ"]), word
        if rng.randrange(2):
            a, b = b, a
        field = a+rng.choice(["/", " ", "\r\n", "\u2028", ".", "", "\n\n"])+b
        yield field, rng.randrange(3), rng.randrange(8, 110), rng.choice([13, 14, 16, 17, 20]), rng.choice([12, 13])


def batches():
    cases = [(s, mode, width, pixels, flags) for s in TEXTS for mode in range(3)
             for width, pixels, flags in ((25, 14, 13), (74, 17, 12))]
    cases += [("ب e\u0301V", 1, 16, 16, 8), ("ت x\u0301/Å", 0, 22, 16, 9)]
    for group, sparse in [(cases, False), (list(seeded()), True)]:
        for start in range(0, len(group), 32):
            yield [(case, list(traces(case[0], sparse))) for case in group[start:start+32]]
