"""Portable APNG inputs generated from the PNG 8 by 8 pass map."""

from struct import pack

from rune.apng import fixtures as f

# Select coordinates by membership in the published tile. The decoder
# instead walks arithmetic progressions from each pass origin.
TILE = (
    "16462646",
    "77777777",
    "56565656",
    "77777777",
    "36463646",
    "77777777",
    "56565656",
    "77777777",
)
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def row_bytes(samples, depth):
    if depth == 8:
        return bytes(samples)
    # Deliberately use nonzero unused bits in the final byte.
    bits = "".join(format(v, f"0{depth}b") for v in samples)
    bits += "1" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big")


def filtered(current, previous, step, kind):
    result = bytearray([kind])
    for i, value in enumerate(current):
        left = current[i - step] if i >= step else 0
        above = previous[i]
        corner = previous[i - step] if i >= step else 0
        target = left + above - corner
        paeth = min((left, above, corner), key=lambda v: abs(target - v))
        predictor = (0, left, above, (left + above) // 2, paeth)[kind]
        result.append((value - predictor) % 256)
    return result


def raster(width, height, color, depth, interlace, seed):
    out = bytearray()
    channels = CHANNELS[color]
    for part in (range(1, 8) if interlace else (0,)):
        previous = None
        for y in range(height):
            samples = []
            for x in range(width):
                if part and int(TILE[y % 8][x % 8]) != part:
                    continue
                base = (x * 11 + y * 29 + seed * 53) % (1 << depth)
                samples.extend((base + c * 67) % 256 for c in range(channels))
            if samples:
                row = row_bytes(samples, depth)
                if previous is None:
                    previous = bytes(len(row))
                out.extend(filtered(row, previous, channels, (seed + part + y) % 5))
                previous = row
    return f.stored(out)


def image(color, depth, interlace, w, h, frames, *, chunks=b"", poster=None):
    raw = f.animation(w, h, *frames, poster=poster)
    header = pack(">IIBBBBB", w, h, depth, color, 0, 0, interlace)
    return f.SIGNATURE + f.chunk(b"IHDR", header) + chunks + raw[33:]


def metadata(color, depth, transparent):
    chunks = b""
    if color == 3:
        colors = bytes((i * 79 + 19) % 256 for i in range(3 << depth))
        chunks += f.chunk(b"PLTE", colors)
        if transparent:
            # Exercise the implicit opaque tail of the alpha table.
            alpha = bytes((i * 43) % 256 for i in range((1 << depth) - 1))
            chunks += f.chunk(b"tRNS", alpha)
    if color == 0 and transparent:
        chunks += f.chunk(b"tRNS", pack(">H", 1))
    if color == 2 and transparent:
        chunks += f.chunk(b"PLTE", b"abc")
        chunks += f.chunk(b"tRNS", pack(">3H", 0, 67, 134))
    return chunks


def containers():
    for interlace in (0, 1):
        for color in CHANNELS:
            for depth in ((1, 2, 4, 8) if color in (0, 3) else (8,)):
                for transparent in ((0, 1) if color in (0, 2, 3) else (0,)):
                    mode = (color, depth, interlace)
                    frames = (
                        f.Frame(17, 15, raster(17, 15, *mode, 0), split=73),
                        f.Frame(7, 5, raster(7, 5, *mode, 1), 3, 7, blend=f.OVER, split=13),
                        f.Frame(1, 9, raster(1, 9, *mode, 2), 16, 6),
                    )
                    yield (
                        f"color-{color}-{depth}-{interlace}-{transparent}",
                        image(*mode, 17, 15, frames, chunks=metadata(color, depth, transparent)),
                    )
    frames = (
        f.Frame(1, 1, f.raster(1, f.RED)),
        f.Frame(1, 1, f.raster(1, f.BLUE)),
    )
    yield "one-pass", image(6, 8, 1, 1, 1, frames)
    mode = (3, 2, 1)
    yield "packed-poster", image(
        *mode, 13, 9,
        [f.Frame(9, 1, raster(9, 1, *mode, 4), 3, 5),
         f.Frame(1, 1, raster(1, 1, *mode, 0), 12, 8)],
        chunks=metadata(3, 2, True),
        poster=raster(13, 9, *mode, 1),
    )


def rejects():
    def single(color, depth, chunks=b"", row=b"\0\0"):
        return image(color, depth, 0, 1, 1, [f.Frame(1, 1, f.stored(row))], chunks=chunks)

    pal = f.chunk(b"PLTE", b"abc")
    alpha = f.chunk(b"tRNS", b"\xff")
    for name, chunks in (
        ("missing", b""),
        ("empty", f.chunk(b"PLTE")),
        ("partial", f.chunk(b"PLTE", b"xy")),
        ("oversized", f.chunk(b"PLTE", b"rgb" * 257)),
        ("depth", f.chunk(b"PLTE", b"rgb" * 3)),
        ("duplicate", pal + pal),
        ("alpha-first", alpha + pal),
        ("extra-alpha", pal + f.chunk(b"tRNS", b"\xff\0")),
        ("repeated-alpha", pal + alpha + alpha),
    ):
        yield "palette-" + name, single(3, 1, chunks)
    for color, depth in ((0, 3), (2, 4), (3, 16), (4, 2), (6, 4), (1, 8), (5, 8)):
        yield f"format-{color}-{depth}", single(color, depth)
    yield "index", single(3, 1, pal, b"\0\x80")
    yield "gray-palette", single(0, 8, pal)
    yield "gray-alpha-palette", single(4, 8, pal, bytes(3))
    yield "gray-key-short", single(0, 8, alpha)
    yield "gray-key-too-high", single(0, 2, f.chunk(b"tRNS", b"\0\4"))
    yield "rgb-key-short", single(2, 8, alpha, bytes(4))
    yield "rgb-key-too-high", single(2, 8, f.chunk(b"tRNS", b"\0\0\1\0\0\0"), bytes(4))
    yield "rgb-palette-after-key", single(2, 8, f.chunk(b"tRNS", bytes(6)) + pal, bytes(4))
    yield "rgba-key", single(6, 8, f.chunk(b"tRNS", bytes(6)), bytes(5))
    yield "gray-alpha-key", single(4, 8, f.chunk(b"tRNS", bytes(2)), bytes(3))
    valid = single(3, 1, pal)
    yield "late-alpha", valid[:-12] + alpha + valid[-12:]
    rgb = single(2, 8, row=bytes(4))
    yield "late-palette", rgb[:-12] + pal + rgb[-12:]

    # The 3 by 2 image has four nonempty passes, each with a filter byte.
    for name, rows in (
        ("extra", bytes(11)),
        ("short", bytes(9)),
        ("last-filter", bytes(6) + b"\5" + bytes(3)),
    ):
        yield "adam7-" + name, image(0, 8, 1, 3, 2, [f.Frame(3, 2, f.stored(rows))])

    good = f.Frame(1, 1, f.stored(b"\0\0"))
    bad = f.Frame(1, 1, f.stored(b"\0\x80"))
    yield "poster-index", image(3, 1, 1, 1, 1, [good], chunks=pal, poster=bad.stream)
    yield "later-index", image(3, 1, 1, 1, 1, [good, bad], chunks=pal)


def plain_name(name):
    # Same pixels and timeline, differing only in the scanline order and filters.
    if name.startswith("color-"):
        parts = name.split("-")
        parts[3] = "0"
        return "-".join(parts)
    return name
