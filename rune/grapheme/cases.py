"""Deterministic UTF-8 caret requests shared by native replay and the Rust capture."""
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import iter_unpack, pack
from subprocess import run

HERE = Path(__file__).resolve().parent

TEXTS = (
    "", "abc", "a\r\nb\rc\nd", "A\0\u0301B", "e\u0301", "a\u0323\u0301",
    "\u0301\u0308x", "a\u200db", "a\ufe0e", "a\ufe0f", "a\u200c\u0301b",
    "🇬🇷🇮🇳🇨🇦🇺", "🇦🇧🇨", "🇦\u0301🇧", "👋🏿", "👩🏽\u200d💻", "👩\u200d👩\u200d👦",
    "🧑\u200d🦽\u200d➡️", "🏳️\u200d🌈", "🏴\U000e0067\U000e0062\U000e007f",
    "9\ufe0f\u20e3", "*\u20e3", "©\u0301\u200d®", "x\u200d💻", "\U0001f1ae\u200d💻",
    "\u0600سَ", "שָׁלוֹם", "أهْلاً", "क्\u200dषि", "क्ष", "क्\u200cष", "्क", "a्क",
    "ক্ক", "ക്ഷ", "ක්‍ර", "กำลัง", "မြန်မာ", "ក្តី", "हिन्दी", "こ\u3099", "日本語",
    "각", "각", "각ᆨ", "नमस्ते\r\n🇯🇵", "Ω\u0301", "и\u0306", "𠀀\U000e0100",
)


def lists(path):
    inside = False
    for line in path.read_text().splitlines():
        if line.startswith("list "):
            inside = True
        elif line == "}":
            inside = False
        elif inside:
            yield from map(int, line.split())


def official(version):
    words = iter(lists(HERE / f"breaks{version}.kn"))
    for count in words:
        mask = next(words)
        text = "".join(chr(next(words)) for _ in range(count))
        stops = [pos for i, pos in enumerate(boundaries(text)) if (mask >> i) & 1]
        assert stops[0] == 0 and stops[-1] == len(text.encode())
        yield text, stops


def boundaries(text):
    pos = 0
    yield pos
    for ch in text:
        pos += len(ch.encode())
        yield pos


def pictographs(version):
    points = list(lists(HERE / "properties.kn")) + [0x110000*4096]
    start = None
    for a in points:
        prop = a//64 if version == 17 else a
        if prop % 16 == 14:
            if start is None:
                start = a//4096
        elif start is not None:
            yield start, a//4096-1
            start = None


def verify_pict(oracle, version):
    result = run([oracle, "--pict"], check=True, capture_output=True, timeout=30)
    groups = [tuple(map(int, line.split())) for line in result.stdout.splitlines()]
    assert groups == list(pictographs(version)), version


def requests(version):
    for text, _ in official(version):
        for pos in boundaries(text):
            yield text.encode(), pos
    for text in TEXTS:
        for pos in boundaries(text):
            yield text.encode(), pos
    # Exercise both sides of every transition, including the beginning and
    # end of algorithmic Hangul. Attach to ZWJ and Indic contexts.
    edges = {p//4096 for p in lists(HERE / "properties.kn")}
    edges.update((0xac00, 0xac01, 0xac1c, 0xd7a4, 0x110000))
    for cp in sorted(edges | {c-1 for c in edges}):
        if not 0 <= cp < 0x110000 or 0xd800 <= cp <= 0xdfff:
            continue
        for sample in ("☀\u200d"+chr(cp), "क्"+chr(cp)+"क", chr(cp)+"\u200d"):
            data = sample.encode()
            yield data, len(data)
            yield data, 0
    # All triples over the rule classes, with and without left context.
    for row in product("a\r\n\0각가각\u0301\u200dा\u0600क☀🇦्\u200c", repeat=3):
        data = "".join(row).encode()
        yield data, len(data)
        yield data, len(row[0].encode())


def encode(data, pos, version):
    return pack("<3i", len(data), pos, version)+data


def key_rows():
    return [(text.encode(), pos) for text in TEXTS for pos in boundaries(text)]


def capture(oracle, version, keys=False):
    if not keys:
        verify_pict(oracle, version)
    rows = key_rows() if keys else list(requests(version))
    stream = b"".join(encode(s, p, version) for s, p in rows)
    command = [oracle, "--keys"] if keys else [oracle]
    result = run(command, input=pack("<I", len(rows))+stream, check=True,
                 capture_output=True, timeout=60)
    assert len(result.stdout) == (72 if keys else 12)*len(rows) and not result.stderr
    return result.stdout


def check_boundaries(version, output):
    results = iter_unpack("<3i", output)
    count = 0
    for text, stops in official(version):
        for pos in boundaries(text):
            before, after, erase = next(results)
            if pos in stops:
                i = stops.index(pos)
                expected = (stops[max(0, i-1)], stops[min(len(stops)-1, i+1)])
                assert (before, after) == expected, (version, repr(text), pos, before, after, expected)
            assert before <= erase <= pos <= after
        count += 1
    assert count == {17: 766, 18: 853}[version]


# Digests of little-endian Rust records, in requests() and key_rows() order.
FROZEN = {
    17: (28742, "6827600c3f10e25e59e875d0d723deeaf38c02a43e3bccb1a093891d2d1b212d",
         "695ffdcf08ffb4b1dda30ea9c992aeae3cdafff010a948d3e227737b95c71d2b"),
    18: (29047, "c451018782feee562378769744fe6ce120bfcbc281d5448a6e93928c8d547247",
         "dc9c5721f1446a508b3e9df3255722b7717751fb8053328cd9db0946a970ab8a"),
}


def verify(version, stops, keys):
    count, stop_digest, key_digest = FROZEN[version]
    assert len(stops) == count*12
    assert len(keys) == 228*6*12
    check_boundaries(version, stops)
    assert sha256(stops).hexdigest() == stop_digest, (version, sha256(stops).hexdigest())
    assert sha256(keys).hexdigest() == key_digest, (version, sha256(keys).hexdigest())


def verify_rust(oracle, version):
    verify(version, capture(oracle, version), capture(oracle, version, keys=True))


if __name__ == "__main__":
    import sys
    if not __debug__:
        raise SystemExit("checks require Python assertions")
    release, exe = sys.argv[1:]
    verify_rust(exe, int(release))
    print("verified Rune boundaries, pictographs and field keys for Unicode", release)
