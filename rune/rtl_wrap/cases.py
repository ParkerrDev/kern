"""Independent multiline Rune capture and equivalent native wire records."""
from itertools import product
from os import environ
from pathlib import Path
from struct import iter_unpack, unpack_from

from rune.bidi_hit.cases import px
from rune.bidi_hit.test_hit import caret, hit, end_of
from rune.font.fixture import bank
from rune.rtl.capture import FACE, execute, fonts, words

HERE = Path(__file__).parent
TEXTS = [
    "بب بب بب", "بَبِبُ تَث س", "ببببببب", "لا بلا لِإ", "رَا زا س", "تْبكَ بِسْم",
    "ب\u200cب س\u200dس", "بَ\u200dبِ ب\u200cه", "١٢ (سَلام) ١٢", "ب 12 س ٣٤ ب",
    "1 [12] ب ", "ب١(٢)3", "12 34 56", "  س  ب   س ", "«بِسْم» {بل} ‹بت›",
    "ب\nس\n", "ب\n\nس", "\nب ١٢\n", "ب 12\n34 س", "س\n١٢ (ب)\nر",
]
CASES = [(s, d, w, p, a) for s in TEXTS for d in range(3)
         for w, p, a in ((18, 16, 1), (34, 16, 0), (48, 13, 1), (64, 20, 0))]
CASES += [(s, 2, w, 16, a) for s in ("\n", "  ", "()", "س    ب", "سَلام 123 ب")
          for w, a in ((1, 0), (1, 1), (32, 1), (160, 0))]


def packet(case, version, actions=()):
    text, mode, width, pixels, anywhere = case
    raw = text.encode()
    if version:
        header = words(len(raw), mode, version, pixels, width, anywhere, len(actions))
    else:
        header = words(len(raw), mode, width, pixels, anywhere & 1, len(actions))
    return header+raw+b"".join(words(*q) for q in actions)


def rust(exe, cases, queries=None):
    kind = "--rtl-query" if queries else "--rtl-measure"
    command = [exe, kind, FACE, Path(environ["RUNE_ROOT"])/"crates/rune/assets/Inter-Regular.ttf"]
    data = words(len(cases))+b"".join(packet(c, None, queries[i] if queries else ())
                                    for i, c in enumerate(cases))
    return execute(command, data)


def encode(row, empty=False):
    # Rune walks runs and glyphs visually. Repack with byte-sorted records
    # without calculating any line end, direction, width or position.
    values = list(map(int, row.split()))
    count = values[0]
    lines = [values[i:i+9] for i in range(1, 1+9*count, 9)]
    if empty:
        # Rune measures a placeholder space but exposes no editable
        # cluster. Keep its metrics, map its synthetic byte to zero.
        assert count == 1 and lines[0][0] == 1 and len(values) == 10
        lines[0][0] = 0
    pos = 1+9*count
    clusters = []
    while pos < len(values):
        head = values[pos:pos+6]
        end = pos+7+4*head[5]
        assert end <= len(values)
        clusters.append((head, values[pos+7:end], values[pos+6]))
        pos = end
    logical = sorted(clusters)
    index, glyphs = {}, []
    for i, (head, part, _) in enumerate(logical):
        index[head[0]] = (i, len(glyphs)//4)
        glyphs.extend(part)
    result = words(0, count, len(clusters), len(glyphs)//4)
    result += b"".join(words(*line[:8]) for line in lines)
    last = 0
    for line in lines:
        first = last
        while last < len(logical) and logical[last][0][1] <= line[0]:
            last += 1
        result += words(line[8], first, last)
    assert last == len(clusters)
    result += b"".join(words(*index[head[0]], x) for head, _, x in clusters)
    result += b"".join(words(*head) for head, _, _ in logical)
    return result+words(*glyphs)


def capture(exe, cases):
    rows = rust(exe, cases).splitlines()
    assert len(rows) == len(cases)
    return [encode(row, not case[0]) for row, case in zip(rows, cases, strict=True)]


def replay(cmd, cases, version, queries=None):
    data = bank(fonts())+b"".join(packet(c, version, queries[i] if queries else ())
                                 for i, c in enumerate(cases))
    raw = execute(cmd, data)
    layouts, results = [], []
    pos = 0
    for i, case in enumerate(cases):
        status, rows, atoms, glyphs = unpack_from("<4I", raw, pos)
        end = pos+16+44*rows+36*atoms+16*glyphs
        assert end <= len(raw) and (not status or end == pos+16), case
        layouts.append(raw[pos:end])
        pos = end
        if queries and not status:
            pos = end_of(raw, end, queries[i])
            results.append(raw[end:pos])
    assert pos == len(raw)
    return layouts, b"".join(results)


def inputs(layout):
    status, rows, atoms, _ = unpack_from("<4I", layout)
    assert status == 0
    pos = 16+44*rows+12*atoms
    clusters = list(iter_unpack("<6I", layout[pos:pos+24*atoms]))
    stops = [0, *(c[1] for c in clusters)]
    assert [c[0] for c in clusters] == stops[:-1]
    for at, side in product(stops, (0, 1)):
        yield caret(at, side)
    for end, origin, advance, top, bottom, *_ in iter_unpack("<8I", layout[16:16+32*rows]):
        left = px(origin)
        right = left+px(advance)
        assert end in stops
        for y in [px(top)-0.25, px(top), (px(top)+px(bottom))/2, px(bottom)-0.25, px(bottom)]:
            for x in [left-1, left, (left+right)/2, right, right+1]:
                yield hit(x, y)
        for x in range(-1, int(px(advance))+2):
            yield hit(left+x, (px(top)+px(bottom))/2)
    for a, b in product(stops, repeat=2):
        yield 2, a, b, 0


def stress():
    from random import Random

    rng = Random(571)
    runs = ["بيت", "سَلام", "تِب", "بببب", "لإ", "رَا", "ب\u200cب", "ب\u200dت",
            "12", "٣٤", "(ب)", "[١٢]", "«بت»", "ب١ب", " "]
    return [("".join(rng.choice(runs)+rng.choice(("", " ", "  ", "\n"))
                     for _ in range(rng.randrange(1, 5))),
             rng.randrange(3), rng.randrange(5, 90), rng.choice((12, 13, 14, 15, 16, 17, 20, 24)),
             rng.randrange(2)) for _ in range(300)]
