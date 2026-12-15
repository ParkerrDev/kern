"""Real TextEdit sequences over caller-supplied static faces."""
from os import environ
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run

from rune.font.fixture import bank
from rune.rtl.capture import FACE, fonts, words
from rune.rtl_wrap.mixed import mixed_stress

HERE = Path(__file__).parent
FREE = 0xffffffff
TEXT = [
    "سَلام AV.txt", "ab ب cd", "ب a/ب.rs", "x_1: ب ٣٤", "بَxبِ", "ب\u200cب_v1",
    "س «Yo»\n١٢", "A\nب\nAV.txt", "ب\n\nx\n", "id_2  س  a", "لا x.zip\n",
    "ب abcdefg", "x ب\u200dب y", "بب بب بب", "a، ب؛ c؟", "AV\nW\nToAV",
]
CASES = [(s, d, w, p, a) for s in TEXT for d in range(3)
         for w, p, a in ((36, 16, 1), (65, 13, 0))]
CASES += [("سَلام AV.txt", 0, 72, 17, 1), ("ب abc", 2, 1, 16, 0),
          ("ب x\n\nس a\n", 2, 24, 15, 1), ("\n", 2, 1, 16, 1),
          ("  ", 1, 2, 17, 0), ("ab  a\nب", 0, 12, 2, 1)]
# Key IDs follow field_key. Raw flags are Shift 1, Cmd 2 and Ctrl 8.
SEQUENCES = (
    ((0, 0), (0, 0), (1, 0), (1, 1), (0, 1)),
    ((1, 0), (1, 0), (0, 0), (0, 1), (1, 1)),
    ((3, 0), (3, 0), (2, 0), (2, 0), (3, 1), (2, 1)),
    ((2, 1), (3, 1), (3, 1), (2, 0), (3, 0)),
    ((5, 0), (4, 0), (5, 1), (2, 1), (3, 1), (4, 1)),
    ((4, 1), (5, 1), (0, 0), (1, 1), (1, 0)),
    ((1, 2), (0, 3), (1, 3), (0, 2)),
    ((4, 8), (5, 9), (4, 9), (5, 8)),
    ((2, 2), (3, 3), (2, 3), (3, 2)),
)


def stops(text):
    # The synthetic alphabet contains only single bases, hard separators, these
    # Latin and Arabic marks and trailing join controls. No host segmentation.
    off = 0
    prev = ""
    for c in text:
        if not ((prev == "\r" and c == "\n") or
                '\u0300' <= c <= '\u036f' or '\u064b' <= c <= '\u0652' or c in '\u200c\u200d'):
            yield off
        prev = c
        off += len(c.encode())
    yield off


def traces(text, sparse=False):
    points = list(stops(text))
    for i, at in enumerate(points):
        for side in (0, 1):
            seqs = SEQUENCES if not sparse else (SEQUENCES[(i+side) % len(SEQUENCES)],)
            for seq in seqs:
                yield at, at, side, FREE, seq
            other = points[(i+1) % len(points)]
            for key in range(6 if not sparse else 2):
                anchor = points[0] if at else points[-1]
                yield anchor, at, side, FREE, ((key, 0), (5-key, 1))
                yield other, at, side, FREE, ((key, 1), (5-key, 0))
                if key < 2:
                    yield other, at, side, FREE, ((key, 0),)


def batches(stress=False, hard=False):
    if hard:
        from rune.rtl_wrap.hard import HARD, stress_hard
        cases = stress_hard() if stress else HARD
    else:
        cases = mixed_stress() if stress else CASES
    for start in range(0, len(cases), 32):
        batch = [(c, list(traces(c[0], stress))) for c in cases[start:start+32]]
        if not hard and not stress and start == 0:
            # Exercise every accepted chord on a shared wrap boundary,
            # in both directions and with or without a selection.
            sample = ("سَلام AV.txt", 0, 72, 17, 1)
            rows = [(anchor, 11, side, FREE, ((key, mods), (2, 0), (3, 1)))
                    for anchor in (0, 11, 17) for side in (0, 1)
                    for key in range(6) for mods in (0, 1, 2, 3, 8, 9, 10, 11)
                    if key >= 2 or mods < 8]
            batch.append((sample, rows))
        yield batch


def packet(case, rows, version):
    text, mode, width, pixels, anywhere = case
    raw = text.encode()
    if version:
        data = bytearray(words(len(raw), mode, version, pixels, width, anywhere, len(rows)))
    else:
        data = bytearray(words(len(raw), width, mode, pixels, anywhere & 1, len(rows)))
    data.extend(raw)
    for anchor, focus, side, goal, sequence in rows:
        data.extend(words(anchor, focus, side))
        if version:
            data.extend(words(goal))
        else:
            assert goal == FREE
        data.extend(words(len(sequence)))
        for key, mods in sequence:
            data.extend(pack("<ii", key, mods))
    return data


def request(batch, version):
    prefix = bank(fonts()) if version else words(len(batch))
    return prefix+b"".join(packet(c, rows, version) for c, rows in batch)


def execute(cmd, data):
    p = run(cmd, input=data, capture_output=True, timeout=180)
    assert p.returncode == 0 and not p.stderr, (p.returncode, p.stderr, len(p.stdout))
    return p.stdout


def capture(exe, batch):
    inter = Path(environ["RUNE_ROOT"])/"crates/rune/assets/Inter-Regular.ttf"
    return execute([exe, "--rtl", FACE, inter], request(batch, None))


def steps(rows):
    return sum(len(t[-1]) for t in rows)


def layout_end(buf, pos=0):
    status, lines, atoms, glyphs = unpack_from("<4I", buf, pos)
    end = pos+16+44*lines+36*atoms+16*glyphs
    assert end <= len(buf) and (not status or end == pos+16)
    return end


def records(raw):
    pos = 0
    while pos < len(raw):
        count, = unpack_from("<I", raw, pos+48)
        end = pos+52+20*count
        assert count <= 8192 and end <= len(raw)
        yield raw[pos:end]
        pos = end


def states(raw):
    return b"".join(r[:48] for r in records(raw))


def replay(cmd, batch, version):
    buf = execute(cmd, request(batch, version))
    pos = 0
    result = bytearray()
    for case, rows in batch:
        status, = unpack_from("<I", buf, pos)
        assert status == 0, (case, status)
        start = pos = layout_end(buf, pos)
        for _ in range(steps(rows)):
            count, = unpack_from("<I", buf, pos+48)
            assert count <= 8192
            pos += 52+20*count
        result.extend(buf[start:pos])
    assert len(buf) == pos
    return result
