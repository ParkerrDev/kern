"""Encode ordered families and verify UTF-8 clusters, sources and glyph records."""
from hashlib import sha256
from struct import pack, unpack_from
from subprocess import run

from rune.font.fixture import HERE, bank, inter, value

PLEX = "fe11304a5fe956d5744e9b6a246cc83d90425245e75a62230044966ca96a7f50"


def fonts(checkout):
    plex = (checkout / "crates/rune/assets/IBMPlexMono-Regular.ttf").read_bytes()
    if sha256(plex).hexdigest() != PLEX:
        raise ValueError("unexpected IBM Plex Mono")
    return [plex, *inter(checkout)]


def request(text, families=((0, 1),), strict=0, pixels=16, weight=400, mono=0):
    data = text.encode() if isinstance(text, str) else text
    first, *fallback = families
    return (pack("<iiifiiii", *first, weight, pixels, mono, len(data), strict, len(fallback))
            + b"".join(pack("<ii", *pair) for pair in fallback) + data)


def responses(command, data):
    result = run(command, input=data, capture_output=True, timeout=30)
    if result.returncode or result.stderr:
        raise AssertionError((result.returncode, len(result.stdout), result.stderr))
    pos = 0
    while pos < len(result.stdout):
        *metrics, n = unpack_from("<5iIi", result.stdout, pos)
        assert 0 <= n <= 4096
        pos += 28
        clusters = [unpack_from("<3iI3i", result.stdout, pos+28*i) for i in range(n)]
        pos += n*28
        sources = [unpack_from("<4i", result.stdout, pos+16*i) for i in range(n)]
        pos += n*16
        count = sum(s[2] for s in sources)
        assert 0 <= count <= 4096
        glyphs = [unpack_from("<iIII", result.stdout, pos+16*i) for i in range(count)]
        pos += count*16
        end = 0
        offset = 0
        for cluster, (face, first, size, missing) in zip(clusters, sources, strict=True):
            start, stop, gid, width, advance, kind, soft = cluster
            assert start == end and stop > start and advance == round(value(width)*16384)
            assert 0 <= face < 8 and first == offset and 0 <= size <= 8
            assert missing == int(gid == 0 and kind != 2)
            assert kind in (0, 1, 2) and soft in (0, 1)
            if kind != 2:
                assert size and glyphs[first][:2] == (gid, width)
            else:
                assert size == 0 and width == 0
            end = stop
            offset += size
        yield metrics, clusters, sources, glyphs


def comparable(words):
    # Parley can negate a zero vertical offset.
    return [0 if word == 0x80000000 else word for word in words]


def reference(command, faces):
    lines = (HERE / "unicode_reference.kn").read_text().splitlines()
    cases = [list(map(int, line.split()[3:-1])) for line in lines]
    pairs = list(zip(*[iter(cases)]*2, strict=True))
    data = bank(faces) + b"".join(request(bytes(text), ((p, 1), (1-p, 1)))
                                   for (p, *text), _ in pairs)
    errors = []
    for index, (((primary, *text), expected), row) in enumerate(
            zip(pairs, responses(command, data), strict=True)):
        metrics, clusters, sources, glyphs = row
        assert metrics[0] == primary and clusters[-1][1] == len(text)
        actual = [metrics[-1]]
        for cluster, (face, first, size, _) in zip(clusters, sources, strict=True):
            actual.extend([cluster[1], face, cluster[3], size])
            for glyph in glyphs[first:first+size]:
                actual.extend(glyph)
        if comparable(actual) != comparable(expected):
            errors.append((index, bytes(text), [(i, a, b) for i, (a, b) in enumerate(
                zip(comparable(actual), comparable(expected))) if a != b][:4],
                len(actual), len(expected)))
    if errors:
        raise AssertionError(errors)
    return len(pairs)
