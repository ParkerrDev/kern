"""Wire helpers shared by the font differential tests and the wrapping example."""
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack, unpack_from
from subprocess import run

from rune.harness import ROOT

HERE = Path(__file__).parent
INTER = {
    "Regular": "40d692fce188e4471e2b3cba937be967878f631ad3ebbbdcd587687c7ebe0c82",
    "Medium": "97ad806f526e41546d46365bb3a393145f75b7b1568913db74549ad8b8dba872",
    "SemiBold": "78a843fade9d4612a5567302fb595b56976eb5fcebf4fea5a5912d638bafcde3",
}


def inter(checkout):
    fonts = []
    for style, digest in INTER.items():
        path = checkout / "crates/rune/assets" / f"Inter-{style}.ttf"
        data = path.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError(f"unexpected font {path}")
        fonts.append(data)
    return fonts


def build(folder, arch):
    exe = Path(folder) / f"font.{arch}"
    run([ROOT / "kern-cross", "build", HERE / "font.kn", "--include", HERE,
         "--target", arch, "--io", "-o", exe], check=True, timeout=45)
    return exe


def bank(fonts):
    return pack("<i", len(fonts)) + b"".join(pack("<i", len(f)) + f for f in fonts)


def request(text, pixels=14, weight=400, first=0, count=1, mono=0):
    data = text.encode() if isinstance(text, str) else text
    return pack("<iiifii", first, count, weight, pixels, mono, len(data)) + data


def responses(command, data, timeout=30):
    result = run(command, input=data, capture_output=True, timeout=timeout)
    if result.returncode or result.stderr:
        raise ValueError((result.returncode, len(result.stdout), result.stderr))
    pos = 0
    while pos < len(result.stdout):
        *metrics, count = unpack_from("<5iIi", result.stdout, pos)
        pos += 28
        if not 0 <= count <= 4096:
            raise ValueError(count)
        clusters = [unpack_from("<3iI3i", result.stdout, pos+28*i) for i in range(count)]
        pos += count*28
        yield metrics, clusters


def value(bits):
    return unpack("<f", pack("<I", bits))[0]


def reference(command, fonts):
    records = [list(map(int, row.split()[3:-1]))
               for row in (HERE / "reference.kn").read_text().splitlines()]
    cases = list(zip(*[iter(records)]*2, strict=True))
    data = bank(fonts) + b"".join(request(bytes(text), value(px), w, count=3)
                                  for (px, w, *text), _ in cases)
    for ((_, w, *text), expected), (metrics, clusters) in zip(
            cases, responses(command, data), strict=True):
        face = {400: 0, 500: 1, 600: 2, 700: 2}[w]
        assert metrics[:5] == [face, 2048, 1984, -494, 0], metrics
        actual = [metrics[-1]]
        prev = 0
        for start, end, gid, bits, scaled, _, _ in clusters:
            assert start == prev and start < end and scaled == round(value(bits)*16384)
            prev = end
            actual.extend((end, gid, bits))
        if prev != len(text) or actual != expected:
            raise AssertionError((bytes(text), w, actual, expected))
    return len(cases)
