"""Export the moving Inter captions as monotone quadratic edges, in device pixels."""
import io
import json
import os
import struct
import subprocess

from .capture import CAPTIONS, DIGITS, HERE, REVISION

FILE = HERE / "curves.json"


def outlines(binary, scale, held=False):
    env = dict(os.environ, TODO_SCALE=str(scale), TODO_OUTLINES="1")
    names = ("Add a todo",) if held else (*CAPTIONS, *DIGITS)
    if held:
        env["TODO_HELD"] = "1"
    raw = subprocess.check_output([binary, *names], env=env, timeout=30)
    stream = io.BytesIO(raw)
    records, pens = {}, []
    for name in names:
        count, _ = map(int, stream.readline().split())
        if count != len(name.replace(" ", "")):
            raise ValueError("unexpected outline count")
        for _ in range(count):
            index, x, y, size = stream.readline().split()
            key = int(index)
            unit = struct.unpack("<f", struct.pack("<I", int(size)))[0]
            if records.setdefault(key, unit) != unit:
                raise ValueError("inconsistent outline units")
            pens.append((key, round(4*float(x)), int(y)))
    texels = stream.read()

    def read(index, fmt="4I"):
        return struct.unpack_from("<"+fmt, texels, 16*index)

    paths = {}
    for key, unit in records.items():
        start, bands, _, _ = read(key)
        edges = {}
        # A band indexes all edges crossing it. Keep each whole edge
        # once. Horizontal edges contribute zero to the winding integral.
        for band in range(start, start+bands):
            first, count, _, _ = read(band)
            for i in range(first, first+2*count, 2):
                points = read(i, "6f")
                if points[1] != points[5]:
                    edges[struct.pack("<6f", *(p*unit for p in points))] = None
        paths[key] = b"".join(edges).hex()
    return [[paths[k], x, y] for k, x, y in pens]


def capture(binary, check):
    paths, placements = {}, []
    for scale, held in ((1, False), (2, False), (1, True), (2, True)):
        for path, x, y in outlines(binary, scale, held):
            placements.append([paths.setdefault(path, len(paths)), x, y])
    lines = [f'  "revision": "{REVISION}",', f'  "pens": {json.dumps(placements)},',
             '  "paths": [', ",\n".join(f'    "{key}"' for key in paths), "  ]"]
    data = "{\n"+"\n".join(lines)+"\n}\n"
    if check:
        if FILE.read_text() != data:
            raise ValueError("moving glyphs changed")
    else:
        FILE.write_text(data)
    print(FILE.name, len(paths), "outlines")


def tables(table):
    font = json.loads(FILE.read_text())
    if font["revision"] != REVISION or len(font["pens"]) != 156:
        raise ValueError("wrong moving captions")
    coordinates, edges, spans = {}, [], []
    for shape in font["paths"]:
        first = len(edges)//2
        for piece in struct.iter_unpack("<6I", bytes.fromhex(shape)):
            x0, y0, x1, y1, x2, y2 = struct.unpack("<6f", struct.pack("<6I", *piece))
            if not (0 <= min(x0, x2) <= x1 <= max(x0, x2) <= 25 and
                    -6 <= min(y0, y2) <= y1 <= max(y0, y2) <= 20):
                raise ValueError("non-monotone or out of bounds glyph")
            for axis in range(2):
                ids = [coordinates.setdefault(p, len(coordinates)) for p in piece[axis::2]]
                edges.append(sum(value << (12*i) for i, value in enumerate(ids)))
        count = len(edges)//2 - first
        if not 1 <= count <= 41:
            raise ValueError("invalid outline length")
        spans.append((first << 6) + count)
    pens = []
    for index, x, y in font["pens"]:
        if not -4 <= x < 1019 or not 0 <= y < 32 or not 0 <= index < len(spans):
            raise ValueError("invalid moving glyph")
        pens.append((spans[index] << 15) + (y << 10) + x+4)
    yield table("pens", pens)
    values = edges + list(coordinates)
    if len(edges) != 3738 or len(coordinates) != 1293:
        raise ValueError("unexpected curve table size")
    yield f"fn coord_base()={len(edges)}"
    for i in range(0, len(values), 256):
        yield table(f"curves{i//256}", values[i:i+256])


def reader():
    lines = ["  proc curve(k) {"]
    for i in range(19):
        lines.append(f"    if k<{256*(i+1)} {{ return curves{i}[k-{256*i}]; }}")
    return "\n".join([*lines, "    return curves19[k-4864];", "  }"])
