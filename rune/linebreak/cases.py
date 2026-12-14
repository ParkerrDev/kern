"""Inputs shared between the two Rust captures and the Kern replay."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack, unpack
from subprocess import run

HERE = Path(__file__).resolve().parent
SAMPLES = (
    "", "a", "one two three", " a  b    c ", "number } gone", "one , two", "ab (cd) [ef]",
    "ab-cd-ef", "12-34 -56 a-78", "x?y/z", "a\u00adb\u2010c\u2011d", "a\u00a0b c",
    "a\u202fb c", "a\u2002b\u2003c", "a\u3000b c", "a\tb\tc", "a\u200bb\u200b c",
    "ab\u2060cd", "a\ufeffb", "a\u0301b c\u0323\u0301", "A\u0308-9 e\u0301", "office fit",
    "a\nb\n", "\n\n", "a\rb\r", "a\r\nb\r\n", "\r\n\nx", "a\u2028b\u2029c",
    "a\x0bb\x0cc\x85d", "漢字漢字", "（漢字）、。漢「字」！", "日本語、今日は。小っさい",
    "東京  日本　言語", "中文（測試）abc123", "한글 단어", "각가", "こ\u3099はん。",
    "a中b文c", "漢\u200b字", "漢\u2060字", "漢\u0301字", "αβ κόσμος", "мир дом",
    "a🙂b🙂c", "🇯🇵🇨🇦🇬🇷", "x👩🏽\u200d💻y", "👩\u200d👩\u200d👦 🏳️\u200d🌈",
    "☀️☀️", "1️⃣2️⃣", "🧑🏿🧑🏻", "🙂\u200b🙂", "ab\u200d🙂 cd", "x \n y",
    "日「本」語", "a...b!c?d /ef", "12,345.67%", "$12.50-2", "a\u00a0 b\n\n",
)


def classes():
    points = []
    for line in (HERE/"data.kn").read_text().splitlines():
        if line.startswith("list lb_state"):
            break
        if line.startswith("  "):
            points.extend(map(int, line.split()))
    return points


def strings():
    yield from SAMPLES
    yield from ("".join(pair) for pair in product(map(chr, range(128)), repeat=2))
    points = classes()
    reps = {}
    for point in points:
        cp, prop = divmod(point, 64)
        if prop == 46:
            continue
        reps.setdefault(prop, chr(cp))
        for c in (cp, cp-1):
            if 0 <= c <= 0x10ffff and not 0xd800 <= c <= 0xdfff:
                yield "漢"+chr(c)+"字"
                yield "A"+chr(c)+" 0"
    reps.update({21: "가", 22: "각"})
    for a, b in product(reps.values(), repeat=2):
        yield a+b
        yield a+"\u0301"+b
        yield a+"\u200d"+b
        yield a+"  "+b+"1"
    for row in product("漢（」、0.$ %\u0301\u200d🇫🙂🏻-a\u200b", repeat=3):
        yield "".join(row)


def capture(exe, texts, *args):
    body = bytearray(pack("<I", len(texts)))
    for text in texts:
        data = text.encode()
        body += pack("<I", len(data))+data
    result = run([exe, *args], input=body, capture_output=True, check=True, timeout=90)
    assert not result.stderr
    return result.stdout


SOFT = "57c42f8eae6f920581b87807d8107cbb6163f6e5ee562792c1992486f48f7680"
LAYOUT = "ee3596f3b4467949a5b2a7151f564994d1aadcae30ef288a5dc3f947a80b3844"
WIDTHS = (1, 9, 16, 24, 33, 48, 72, 120, 512)


def freeze(raw):
    assert sha256(raw).hexdigest() == LAYOUT
    lines = iter(raw.decode().splitlines())
    for i, text in enumerate(SAMPLES):
        key, *words = next(lines).split()
        assert key == "atoms" and len(words)%4 == 0
        atoms = []
        for end, bits, hard, continuation in zip(*[iter(map(int, words))]*4, strict=True):
            width = unpack("<f", pack("<I", bits))[0] * 1024
            assert width.is_integer() and not continuation
            atoms.extend((end, int(width), hard))
        yield f"list lb_atoms{i} {{"
        yield "  " + " ".join(map(str, [len(atoms)//3, *atoms]))
        yield "}"
        yield f"list lb_lines{i} {{"
        for mode, width in product((0, 1), WIDTHS):
            any_flag, limit, *ends = map(int, next(lines).split())
            assert (any_flag, limit) == (mode, width)
            # Rune shapes one placeholder byte for an empty paragraph.
            assert ends[-1] == (len(text.encode()) or 1)
            if not text:
                assert ends == [1]
                ends = [0]
            yield "  " + " ".join(map(str, [len(ends), *ends]))
        yield "}"
    assert next(lines, None) is None


def reference(exe):
    return "\n".join(freeze(capture(exe, SAMPLES, "--layout")))+"\n"


def verify_rust(exe):
    from rune.linebreak.generate import generate
    assert generate(exe) == (HERE/"data.kn").read_text()
    assert reference(exe) == (HERE/"reference.kn").read_text()
    soft = capture(exe, list(strings()))
    assert len(soft) == 122867 and sha256(soft).hexdigest() == SOFT


if __name__ == "__main__":
    import sys
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    verify_rust(sys.argv[1])
    print("line data, 122867 soft flags and 1044 wrapped layouts match Rune")
