"""Independent Rust glyph capture and tight binary record comparison."""
from hashlib import sha256
from os import environ
from pathlib import Path
from struct import pack, unpack_from
from subprocess import run

from rune.font.fixture import bank, inter

HERE = Path(__file__).parent
FACE = Path(environ.get("RUNE_RTL_FACE", "/usr/share/fonts/noto/NotoSansArabic-Regular.ttf"))
DIGEST = "bdff3e5659d67e67def05b33f749683b9376ae819d65d3dd62ac4640b3aaef48"


def fonts():
    font = FACE.read_bytes()
    if sha256(font).hexdigest() != DIGEST:
        raise ValueError(f"unexpected font {FACE}")
    return [font, inter(Path(environ["RUNE_ROOT"]))[0]]


def words(*values):
    return pack(f"<{len(values)}I", *values)


def request(case, version=None):
    text, direction, pixels = case
    data = text.encode()
    extra = () if version is None else (version,)
    return words(len(data), direction, *extra, pixels)+data


def execute(cmd, data):
    result = run(cmd, input=data, capture_output=True, timeout=90)
    assert not result.returncode and not result.stderr, (result.returncode, result.stderr)
    return result.stdout


def record(row):
    values = list(map(int, row.split()))
    clusters, glyphs = [], []
    pos = 0
    while pos < len(values):
        cluster = values[pos:pos+6]
        assert len(cluster) == 6
        clusters.extend(cluster)
        pos += 6
        end = pos+4*cluster[-1]
        assert end <= len(values)
        glyphs.extend(values[pos:end])
        pos = end
    return words(0, len(clusters)//6, len(glyphs)//4, *clusters, *glyphs)


def capture(exe, cases):
    data = words(len(cases))+b"".join(request(c) for c in cases)
    rows = execute([exe], data).splitlines()
    assert len(rows) == len(cases)
    return [record(row) for row in rows]


def replay(cmd, cases, version, faces=None):
    data = bank(faces or fonts())+b"".join(request(c, version) for c in cases)
    raw = execute(cmd, data)
    pos = 0
    result = []
    for case in cases:
        status, clusters, glyphs = unpack_from("<III", raw, pos)
        end = pos+12+24*clusters+16*glyphs
        assert end <= len(raw) and (not status or end == pos+12), case
        result.append(raw[pos:end])
        pos = end
    assert pos == len(raw)
    return result
