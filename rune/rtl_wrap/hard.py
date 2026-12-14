"""Original UTF-8 for Rune. Bit 4 enables hard separators only on the native side."""
from random import Random

BREAKS = ("\r\n", "\r", "\n", "\u2028", "\u2029")
TEXTS = ["", "\r\n\r\n", "\r\n\n\r", "بَ\r\n\r\nAV.txt", "ب\r\nس\r\n",
         "ب\u200d\r\nب", "سَلام AV.txt\r\n\r\nب x", "a\r\nب\u2028\u2029A",
         "ب  \r\n  x\n", "a\r\r\nb", "a\n\rb", "\r\nA\rب\n\r\n", "ب\r\n١٢٣ A"]
for sep in BREAKS:
    TEXTS.extend([sep, "ب"+sep+"ب", sep+"AV"+sep+sep+"بِ"+sep, "id_2"+sep+"سَلام",
                  "ب A"+sep+"V ب", "ب "+sep+" ١٢"+sep+"x"])
HARD = [(s, d, w, p, flags) for s in TEXTS for d in range(3)
        for w, p, flags in ((24, 17, 5), (120, 16, 4))]
HARD.extend([("", 2, 1, 128, 5), ("\r\n\r\n", 2, 1, 1, 4),
             ("سَلام AV.txt\r\n\r\nAV.txt", 0, 72, 17, 5)])


def stress_hard():
    rng = Random(883)
    runs = ["", "", "ب", "لا", "بَ", "ب\u200cب", "سَلام", "AV", "x_1", "To.txt",
            "س ١٢", "a ب", "ب a", "  ", "ب، x", "a/b.rs"]
    result = []
    for _ in range(180):
        text = "".join(rng.choice(runs)+rng.choice(BREAKS) for _ in range(rng.randrange(1, 5)))
        result.append((text+rng.choice(runs), rng.randrange(3), rng.randrange(1, 102),
                       rng.choice((12, 13, 15, 16, 17, 22)), rng.choice((4, 5))))
    return result
