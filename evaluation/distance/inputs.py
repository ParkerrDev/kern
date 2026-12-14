"""Pin the two public word lists and the two external implementations."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

OUT = Path("build/race")
SRC = Path("evaluation/distance")
BASE = "https://raw.githubusercontent.com/bddicken/languages/48fce55eef1aab3d88cbc969ae0824d6fca31fcc/levenshtein/"
GIST = "https://api.github.com/gists/6cad629efa6b6a8bb611913e535a5210/9e5b48e556c00e02d1c8ec55e41013928e2914c4"
FILES = {
    "input.txt": (BASE + "input.txt", "41052e433aec67a35420b3d2ad6d68a84d7527f3c3cd8426cc7fed9cb14efbeb"),
    "levenshtein-words.txt": (BASE + "levenshtein-words.txt", "d56994d755a1c7f7e89a6a35994c58b448ea664e822fb8c81b30d7a7a34967cb"),
    "mk.txt": ("https://pastebin.com/raw/8mRh8GDp", "9f610bcf38b4dbe953f454f07ebbd1265b5135427246a54fc5f640ff04c6c46d"),
    "gist.clvr": (GIST, "46caed161cf081a447f76a58edfcff414e47a6d40c3876cde2afdc316c6e3467"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch(name):
    url, expected = FILES[name]
    path = OUT / name
    if path.exists():
        data = path.read_bytes()
    else:
        with urlopen(url, timeout=30) as response:
            data = response.read()
        if url == GIST:
            data = json.loads(data)["files"]["levenshtein.clvr"]["content"].encode()
    if digest(data) != expected:
        raise ValueError(f"Unexpected contents of {name}")
    if not path.exists():
        path.write_bytes(data)
    return data.decode()


def oracle(a, b):
    """Myers bit vectors, independent of the competitors' row recurrence."""
    if not a:
        return len(b)
    masks = {}
    for i, ch in enumerate(a):
        masks[ch] = masks.get(ch, 0) | (1 << i)
    positive, negative = -1, 0
    top = 1 << (len(a) - 1)
    score = len(a)
    for ch in b:
        eq = masks.get(ch, 0)
        vertical = eq | negative
        horizontal = (((eq & positive) + positive) ^ positive) | eq
        plus = negative | ~(horizontal | positive)
        minus = positive & horizontal
        score += bool(plus & top) - bool(minus & top)
        plus = (plus << 1) | 1
        positive = (minus << 1) | ~(vertical | plus)
        negative = plus & vertical
    return score


def expected(words):
    return "".join(f"{oracle(x, y)}\n" for i, x in enumerate(words)
                   for y in words[i+1:]).encode()
