"""Small sfnt records for testing without installed fonts or raster data."""
from struct import pack


def words(*fields):
    return pack(f">{len(fields)}H", *fields)


def sfnt(tables):
    start = 12 + 16*len(tables)
    header = pack(">IH6x", 65536, len(tables))
    blob = bytearray()
    for tag, data in tables.items():
        header += pack(">4s4xII", tag.encode(), start+len(blob), len(data))
        blob.extend(data)
        blob.extend(bytes(-len(blob) % 4))
    return header + blob


def tables(weight=400, wide=False):
    # Space and A use idDelta, B uses the glyph array with a nonzero delta.
    body = words(4, 0, 0, 8, 8, 2, 0, 32, 65, 66, 65535, 0, 32, 65, 66, 65535,
                 65505, 65473, 1, 1, 0, 0, 4, 0, 2)
    body = words(4, len(body)) + body[4:]
    if wide:
        body = pack(">10I", 12 << 16, 40, 0, 2, 32, 32, 1, 65, 66, 2)
    return {"head": bytes(12) + pack(">I2xH", 0x5f0f3cf5, 1000),
            "maxp": bytes(4) + words(4),
            "hhea": pack(">4xhhh24xH", 800, -200, 60, 3),
            "hmtx": words(0, 0, 300, 0, 600, 0, 0),
            "OS/2": bytes(4) + words(weight),
            "cmap": words(0, 1, 3, 10 if wide else 1, 0, 12) + body}


def layout(tag, kind, sub):
    # One Latin default feature with a single lookup.
    script = words(1) + b"latn" + words(8, 4, 0, 0, 65535, 1, 0)
    feature = words(1) + tag + words(8, 0, 1, 0)
    lookup = words(1, 4, kind, 0, 1, 8) + sub
    return words(1, 0, 10, 10+len(script), 10+len(script)+len(feature)) + script + feature + lookup


def kern(delta):
    return layout(b"kern", 2, words(1, 18, 4, 0, 1, 12, 1, 3, delta % 65536, 1, 1, 2))


def ligature(gid):
    return layout(b"liga", 4, words(1, 18, 1, 8, 1, 4, gid, 2, 3, 1, 1, 2))
