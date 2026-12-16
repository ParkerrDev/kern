"""Fresh inputs selected independently of the original field strings for each task."""
from functools import lru_cache
import random
import string

from evaluation.arguments.run import compact
from evaluation.field.cases import NUMERIC, TASKS, answer, inputs
from evaluation.field.run import HERE, LANGS, source

VARIANTS = {
    "edit": "diagonal/column",
    "lis": "tails/mask",
    "balanced": "arithmetic/balanced/fast",
    "coins": "arithmetic/coins/fast",
    "palindromes": "centers/steps",
    "bigrams": "slices/bigrams/stamp",
    **{t: f"slices/{t}/slice" for t in ("common", "period", "border")},
    **{t: f"streaks/{t}/fast" for t in ("run_length", "ascent", "alternating")},
    **{t: f"digits/{t}/fast" for t in ("window", "smoothing")},
    **{t: f"digits/{t}/local" for t in ("collatz", "luhn")},
}


def program(task, lang):
    if task in VARIANTS and lang in ("Metal", "C", "Go"):
        path = HERE.parent / (VARIANTS[task]+"."+LANGS[lang])
        text = path.read_text()
        if task == "palindromes" and lang == "Metal":
            text = text.replace('number(1, total);\n    say("");', 'say(total);')
        return text
    if lang != "Metal":
        return source(task, lang).read_text()
    text = compact(task)
    if task in NUMERIC:
        text = text.replace("    var total = 0;\n", "")
        text = text.replace("  buf data[256];", "  buf data[256];\n  var total;")
    return text


def draw(task, rng, n):
    pick = rng.choice
    if task in NUMERIC:
        top = dict(zeros=99999999, root=99999999, modpower=99999999, reverse=99999999,
                   fibonacci=5000, josephus=5000, coins=256).get(task, 20000)
        return str(rng.randint(1, top))
    if task == "clock_time":
        return f"{rng.randrange(pick([24, 36])):02}:{rng.randrange(pick([60, 90])):02}"
    if task == "ipv4":
        return ".".join(str(rng.randrange(pick([256, 300]))) for _ in range(4))
    if task == "csv_fields":
        return ",".join(pick(['"p,q"', "z", "cd", '"b""a"', ""]) for _ in range(1+n//5))
    if task == "percent":
        return "".join(pick(["q", "%61", "x", "y", "%2F"]) for _ in range(1+n//3))
    if task == "depth" and rng.randrange(2):
        return "("*n + ")"*n
    if TASKS[task] == "Strings" or task == "edit":
        alphabet = pick(["ab", "bcde", "abcdefgh"])
    else:
        alphabet = {"tabs": "ac\t", "words_ascii": "xy  z", "capitals": string.ascii_letters,
                    "binary": "01", "run_length": "bbc", "depth": "()",
                    "identifier": pick(["_xyz13", "az8-"])}.get(task, string.digits)
    return "".join(rng.choices(alphabet, k=n))


@lru_cache(None)
def fresh(task):
    rng = random.Random("renewal-1/"+task)
    used = set(inputs(task))
    out = []
    for _ in range(2000):
        n = rng.choice((4, 8, 15, 23, 39, 63, 95, 127))
        s = draw(task, rng, n)
        if s not in used and 0 < len(s) <= 256:
            used.add(s)
            out.append((s, answer(task, s)))
            if len(out) == 40:
                return out
    raise ValueError(task)
