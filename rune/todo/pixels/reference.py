"""Build Todo CPU reference scenes from the published host and fresh Rune glyphs."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import struct
import subprocess
import tempfile

from rune.paint import srgb
from rune.paint.scenes import _paint, _scene, ZERO
from rune.todo.canvas_cases import crowded, reference
from rune.todo.stream_cases import event
from rune.todo.test_app import oracle
from .capture import HERE, REVISION, read, check_source

FRAMES = HERE / "frames.json"
DRAW = event(10, 0, 0, 0)
ITEM = struct.Struct("<7i32s")
BOUNDS = (0, 0, 360, 240)


def traces():
    first = event(0, 0, 0, 0)
    timed = event(0, 1, 0, 0)
    tab = event(6, 1, 0, 0)
    tick = event(7, 16667, 0, 0)
    yield "initial", first
    yield "timed", timed
    yield "focus", first + tab
    yield "remove-focus", first + tab*2
    yield "press", timed + event(1, 44, 98, 1) + tick*6
    yield "toggle", first + event(9, 0, 0, 1) + tick*4
    yield "empty", first + event(9, 1, 0, 0)*3
    yield "insert", timed + event(9, 6, 0, 1) + tick*3
    yield "exit", timed + event(9, 1, 0, 1) + tick*5
    yield "crowded", crowded()
    yield "fading", crowded() + tick*9
    yield "settled", crowded() + tick*15


def cases(exe):
    for name, events in traces():
        state = reference(exe, events)
        records = reference(exe, events+DRAW)
        if not records.startswith(state):
            raise ValueError("non-deterministic reference")
        yield name, records[len(state):]
    # These synthetic records cover serials that would take billions of clicks.
    bg = ITEM.pack(0, 0, 0, 360, 240, 0, 0x121314, b"")
    examples = [4, 80, 107, 247, 7777, 41197, 1234567890, 4294967295, 987654321]
    titles = [ITEM.pack(1, 64, 12+22*i, 202, 16, 0, 0xEFF0F2, f"Todo {n}".encode())
              for i, n in enumerate(examples)]
    yield "serials", struct.pack("<I", len(titles)+1)+bg+b"".join(titles)
    yield "edges", struct.pack("<I", 4)+bg+ITEM.pack(0, -3, -7, 32, 14, 12, 0xD3C528, b"") + \
        ITEM.pack(0, 359, 0, 1, 4, 2, 0x987654, b"")+ITEM.pack(2, 330, 230, 46, 16, 0, 0xFFFFFF, b"Remove")


def scene(canvas, glyphs):
    count, = struct.unpack_from("<I", canvas)
    items = list(ITEM.iter_unpack(canvas[4:]))
    if len(items) != count:
        raise ValueError("invalid reference list")
    # Ask Rune for every complete caption. No use of the Kern mask table or its pen arithmetic.
    names = {t.rstrip(b"\0").decode() for k, *_, t in items if k in (1, 2)}
    runs = read(glyphs, sorted(names))
    size = 384
    data = bytearray(size*size)
    masks = {}
    primitives = []
    clip = BOUNDS
    for kind, x, y, w, h, r, rgb, text in items:
        color = [srgb.decode((rgb >> shift) & 255) for shift in (16, 8, 0)]+[1]
        if kind == 0:
            primitives.append(_paint(0, (x, y, w, h), fill=color, border=ZERO,
                                     clip=clip, radii=(r,)*4))
        elif kind == 3:
            clip = (x, y, x+w, y+h)
        elif kind == 4:
            clip = BOUNDS
        elif kind in (1, 2):
            for dx, dy, gw, gh, pixels in runs[text.rstrip(b"\0").decode()][1]:
                mask = (gw, gh, pixels)
                if mask not in masks:
                    if len(masks) >= 144 or max(gw, gh) > 32:
                        raise ValueError("reference atlas overflow")
                    v, u = (n*32 for n in divmod(len(masks), 12))
                    masks[mask] = u, v
                    for row in range(gh):
                        start = (v+row)*size+u
                        data[start:start+gw] = bytes.fromhex(pixels)[row*gw:(row+1)*gw]
                u, v = masks[mask]
                primitives.append(_paint(2, (x+dx, y+dy, gw, gh), fill=color, border=ZERO,
                                         clip=clip, uv=(u, v, 0, 0)))
        else:
            raise ValueError("unknown record")
    result = _scene(*primitives, size=BOUNDS[2:])
    result["atlas"] = dict(width=size, height=size, data=list(data))
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("rune", type=Path)
    cli.add_argument("glyphs", type=Path)
    cli.add_argument("renderer", type=Path)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    check_source(args.rune)
    hashes = {}
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        path = work / "scene.json"
        for name, canvas in cases(oracle(work)):
            path.write_text(json.dumps(scene(canvas, args.glyphs)))
            digest = subprocess.check_output([args.renderer, "--scene", path], text=True, timeout=15)
            key, value = digest.strip().split("=")
            if key != "blake3" or len(bytes.fromhex(value)) != 32:
                raise ValueError("unexpected Rune output")
            hashes[name] = dict(canvas_sha256=sha256(canvas).hexdigest(), rgba_blake3=value)
    data = json.dumps(dict(revision=REVISION, frames=hashes), indent=2)+"\n"
    if args.check:
        if data != FRAMES.read_text():
            raise ValueError("reference frames differ")
    else:
        FRAMES.write_text(data)
    print(len(hashes), "reference frames")


if __name__ == "__main__":
    main()
