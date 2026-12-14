"""Synthetic plain fields spanning script, font, wrap and direction changes."""
from random import Random

SAMPLES = [
    "ب abc", "file ب", "سَلام AV.txt", "ب (a_b2) ب", "a/ب/c.rs", "a.b-1/ملف",
    "ص: v2.0", "س! tmp_42", "سَ a+b=c", "out[2] ب", "ت x->y", "a@b.س",
    "بِ foo/bar", "بَxبِ", "Xب\u200dبY", "ب\u200cب_v1", "س «Yo»", "a:١٢ ب",
    "آ #12: ok", "لا x.zip\n", "AV\nب\n\nTo", "id_2  س  a", "ب ./a-b", "ب A1_B2",
    "a، ب؛ c؟", "ب ١٢٫٣٪ x", "س ١٬٢٣٤kb", "ملف 'x.y'", "a\\س\\v.2", "س \"A\"!",
]
MIXED = [(s, d, w, p, a) for s in SAMPLES for d in range(3)
         for w, p, a in ((28, 16, 1), (49, 13, 0), (72, 17, 1), (180, 20, 0))]
MIXED += [(f"ب a{chr(i)}V", 0, 34, 16, 1) for i in range(33, 127)]


def mixed_stress():
    rng = Random(1907)
    names = ["AV", "foo", "To", "fi", "x_1", "v2", "1a", "x9", "id", "office", "aB", "Yo"]
    marks = [".", "/", "-", ":", "_", "..", "=", ",", " ", "  ", "،", "\n", ""]
    bases = ["ملف", "تَ", "ب", "سَلام", "لا", "١٢ب", "ب\u200dب", "س\u200cس"]
    cases = []
    for _ in range(300):
        name = rng.choice(names)+rng.choice(marks)+rng.choice(names)
        left, right = rng.choice(bases), name
        if rng.randrange(2):
            left, right = right, left
        text = left+rng.choice(marks)+right+rng.choice(("", " ", "!", "\n", ".rs", " (a)"))
        cases.append((text, rng.randrange(3), rng.randrange(8, 114),
                      rng.choice((12, 13, 15, 16, 17, 20, 24)), rng.randrange(2)))
    return cases


def pairs():
    symbols = "".join(chr(i) for i in range(32, 127))+"،؛؟٪٫٬"
    return [("ب "+a+b, 0, 128, 16, 0) for a in symbols for b in symbols]


def punctuation():
    rng = Random(12345)
    parts = ["ع", "أ", "ل", "ف", "لا", "بَ", "X", "AV", "To", "في", "ok", "a", "Z", "1",
             "/", "a:", "،", "؛", "؟", "_", " ", ".", ",", "...", " @", "+", "?", "-", '"',
             "(", ")", "~", "<", ">", "=", "@", "\\", "12", "%", "[", "]", "١٢", "\n",
             "@V", "Xx", "ay", "؛ "]
    return [("".join(rng.choices(parts, k=rng.randrange(3, 21))), rng.randrange(3),
             rng.randrange(12, 120), rng.choice((12, 13, 14, 16, 17, 21, 24, 32)), rng.randrange(2))
            for _ in range(3800)]
