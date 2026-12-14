"""Measure only logical cluster advances and line metrics before querying Rune."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from struct import pack, unpack
from subprocess import run

from rune.bidi.cases import MEASURED

HERE = Path(__file__).resolve().parent
SAMPLES = [*MEASURED, "و123", "aאבb", "א12ב", "א (A) 12", "a\u200bאב\u200bX",
           "אב👩🏽\u200d💻 x", "🇨🇦 שָׁלוֹם", "a \n\nב 12\n", "abc\n", "א\n", "123", "   "]
CASES = [*product(SAMPLES, [0], [0, 44]), *product(SAMPLES[3:13], [1, 2], [0, 72])]
FROZEN = "0a492462c92f7567bb814f99ff2655f6a444ba2c849d416d6429130a0b5528d0"


def bits(value):
    return unpack("<I", pack("<f", value))[0]


def px(value):
    return unpack("<f", pack("<I", value))[0]


def words(values):
    return pack(f"<{len(values)}I", *values)


def split(values):
    n = values[0]
    stop = 1+8*n
    return ([values[i:i+8] for i in range(1, stop, 8)],
            [values[i:i+2] for i in range(stop, len(values), 2)])


def queries(values):
    lines, atoms = split(values)
    stops = [0, *(a[0] for a in atoms)]
    for i, at in enumerate(stops):
        for side in (0, 1):
            yield 0, at, side, bits([0, 1, 1.25][i % 3])
    for _, origin, advance, top, bottom, *_ in lines:
        x, end = px(origin), px(origin)+px(advance)
        mid = (px(top)+px(bottom))/2
        for y in (px(top)-1, px(top), mid, px(bottom), px(bottom)+1):
            for target in (x-32, x, (x+end)/2, end, end+32):
                yield 1, bits(target), bits(y), bits(1)
        for i in range(-1, int(px(advance)*2)+3):
            yield 1, bits(x+i/2), bits(mid), bits(1)
    for a, b in product(stops, repeat=2):
        yield 2, a, b, 0


def capture(exe, layouts=None, cases=CASES):
    cmd = [exe]
    if layouts is None:
        cmd.append("--measure")
    request = bytearray(words([len(cases)]))
    for i, (text, mode, width) in enumerate(cases):
        raw = text.encode()
        actions = [] if layouts is None else list(queries(layouts[i]))
        request.extend(words([len(raw), mode, width, len(actions)]) + raw)
        for action in actions:
            request.extend(words(action))
    result = run(cmd, input=request, capture_output=True, check=True, timeout=90)
    assert not result.stderr, result.stderr[:200]
    return result.stdout


def tables(layouts):
    body = []
    for i, row in enumerate(layouts):
        assert 0 < len(row) <= 256
        body.append(f"list measured{i} {{")
        for j in range(0, len(row), 8):
            body.append("  " + " ".join(map(str, row[j:j+8])))
        body.append("}")
    return "\n".join([*body, ""])


def frozen():
    text = (HERE/"measured.kn").read_text()
    rows = [list(map(int, part.split("{")[1].split())) for part in text.split("}")[:-1]]
    assert len(rows) == len(CASES) and tables(rows) == text
    return rows


def verify(exe, layouts):
    assert capture(exe).splitlines() == [b" ".join(str(x).encode() for x in row)
                                         for row in layouts]
    fresh = capture(exe, layouts)
    assert sha256(fresh).hexdigest() == FROZEN
    return fresh


def stress(exe):
    rng = Random(3318)
    alphabet = "ABCáą  אבגسص123٤$%.!\u200c\u2066\u2067\u2068\u2069\u200b\n\t"
    cases = [("".join(rng.choices(alphabet, k=rng.randrange(1, 18))),
              i % 3, rng.choice((0, 29, 64))) for i in range(400)]
    measured = capture(exe, cases=cases)
    assert sha256(measured).hexdigest() == "ee7b2ef4c65f87123983bba4e7d27c1f19b097888024593cd325266fe3a8432c"
    layouts = [list(map(int, line.split())) for line in measured.splitlines()]
    fresh = capture(exe, layouts, cases)
    assert sha256(fresh).hexdigest() == "6b1244c82c9754b37e80cb23a86035a696a073b6a6d7c328add44c5f1b8053ff"
    return cases, layouts, fresh
