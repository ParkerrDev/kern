"""Rebuild the GIF frame references with Rune's locked image dependency.

Run python3 -B -m rune.animated.gif_capture --check from the repository root.
Use --image to select a trusted Cargo build with its dependency files in place.
Omit --check to refresh gifs.json.
"""

import argparse
import json
import struct
import subprocess
from hashlib import sha256, shake_256
from pathlib import Path
from tempfile import TemporaryDirectory

from rune.animated.capture import REVISION, capture

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REFERENCE = HERE / "gifs.json"
PALETTE = bytes.fromhex("002244 ff9050 18ad63 fee450")
LOCAL = bytes.fromhex("f4ffff 2953ff 65218c 9be4f0")


def codes(pixels, clear):
    """Encode phrases until the 12-bit table fills, then start a fresh table."""
    yield clear
    table = {}
    prefix = pixels[0]
    for byte in pixels[1:]:
        pair = prefix, byte
        if pair in table:
            prefix = table[pair]
            continue
        yield prefix
        slot = clear + 2 + len(table)
        if slot == 4096:
            yield clear
            table.clear()
        else:
            table[pair] = slot
        prefix = byte
    yield prefix
    yield clear + 1


def raster(pixels, bits, block):
    return pack_codes(codes(pixels, 1 << bits), bits, block)


def pack_codes(stream, bits, block):
    clear = 1 << bits
    slot = clear + 1
    buffer = used = 0
    packed = bytearray()
    for code in stream:
        buffer |= code << used
        used += min(12, slot.bit_length())
        slot = clear + 1 if code == clear else slot + 1
        while used >= 8:
            packed.append(buffer & 255)
            buffer >>= 8
            used -= 8
    if used:
        packed.append(buffer)
    parts = [bytes([bits])]
    for offset in range(0, len(packed), block):
        chunk = packed[offset : offset + block]
        parts.extend((bytes([len(chunk)]), chunk))
    return b"".join(parts) + b"\0"


def table_flags(palette):
    return 0x80 | ((len(palette) // 3).bit_length() - 2) if palette else 0


def screen(w, h, palette=PALETTE):
    return b"GIF89a" + struct.pack("<HHBBB", w, h, table_flags(palette), 0, 0) + palette


def frame(
    w,
    pixels,
    *,
    x=0,
    y=0,
    delay=4,
    disposal=1,
    transparent=None,
    palette=b"",
    interlace=False,
    block=255,
    bits=2,
):
    rows = [pixels[i : i + w] for i in range(0, len(pixels), w)]
    flags = table_flags(palette)
    if interlace:
        rows = rows[::8] + rows[4::8] + rows[2::4] + rows[1::2]
        flags |= 0x40
    control = (disposal << 2) | int(transparent is not None)
    return (
        struct.pack("<4BHBB", 33, 249, 4, control, delay, transparent or 0, 0)
        + struct.pack("<B4HB", 44, x, y, w, len(rows), flags)
        + palette
        + raster(b"".join(rows), bits, block)
    )


def containers():
    yield "single", screen(1, 1) + frame(1, b"\x03", delay=0) + b";"
    yield (
        "transparent",
        (
            screen(4, 2)
            + frame(4, bytes([0, 1, 2, 3] * 2), transparent=1, delay=1)
            + frame(4, bytes([0, 0, 2, 3, 1, 0, 0, 2]), palette=LOCAL, transparent=0)
            + b";"
        ),
    )
    yield (
        "disposal",
        (
            screen(5, 4)
            + frame(5, bytes([1, 2] * 10), disposal=0)
            + frame(3, bytes([0, 3, 1, 2, 1, 3]), x=1, y=1, disposal=3, palette=LOCAL)
            + frame(2, bytes([3, 0, 0, 3]), x=3, y=2, transparent=0, disposal=2)
            + frame(1, bytes([0, 1, 2, 3]), transparent=1, delay=13)
            + b";"
        ),
    )
    yield (
        "interlaced",
        (
            screen(5, 11, b"")
            + frame(5, bytes(i % 4 for i in range(55)), palette=LOCAL, interlace=True)
            + frame(
                3,
                bytes(i % 4 for i in range(24)),
                palette=PALETTE,
                x=2,
                y=1,
                interlace=True,
                block=1,
            )
            + b";"
        ),
    )
    yield (
        "one-byte-blocks",
        (
            screen(31, 5)
            + b"!\xfe\x03one\x03two\0"
            + frame(31, bytes([2]) * 155, block=1)
            + frame(31, bytes(i % 4 for i in range(155)), block=1)
            + b";"
        ),
    )
    colors = shake_256(b"palette").digest(768)
    noise = shake_256(b"dictionary reset").digest(80 * 64)
    yield "reset", screen(80, 64, colors) + frame(80, noise, bits=8) + b";"


def examples():
    """Replay with checked-in frame digests. No Rust toolchain is needed."""
    reference = json.loads(REFERENCE.read_bytes())
    for (name, data), row in zip(containers(), reference["images"], strict=True):
        if row["name"] != name or row["sha256"] != sha256(data).hexdigest():
            raise ValueError(f"changed GIF source for {name}")
        times = tuple(frame["inside"] for frame in row["frames"])
        hashes = tuple(frame["rgba_sha256"] for frame in row["frames"])
        yield name, data, row["width"], row["height"], times, hashes


def compile_decoder(image, dest):
    deps = image.parent
    info = deps / (image.stem.removeprefix("lib") + ".d")
    if "/image-0.25.10/src/lib.rs" not in info.read_text():
        raise ValueError("expected Cargo output for image 0.25.10")
    gif = list(deps.glob("gif-*.d"))
    if len(gif) != 1 or "/gif-0.14.2/src/lib.rs" not in gif[0].read_text():
        raise ValueError("expected a single gif 0.14.2 dependency")
    subprocess.run(
        [
            "rustc",
            "+1.99.1",
            "--edition=2024",
            "-Dwarnings",
            "-Ccodegen-units=1",
            "-Coverflow-checks=yes",
            "-L",
            f"dependency={deps}",
            "--extern",
            f"image={image}",
            HERE / "gif_oracle.rs",
            "-o",
            dest,
        ],
        check=True,
        timeout=60,
    )


def record(decoder, name, data, ends):
    raw = subprocess.check_output([decoder], input=data, timeout=10)
    w, h = struct.unpack_from("<II", raw)
    size = w * h * 4
    if not ends or not size or len(raw) != 8 + len(ends) * size:
        raise ValueError(f"frame count or dimensions disagree for {name}")
    frames = []
    start = 0.0
    for i, end in enumerate(ends):
        offset = 8 + i * size
        rgba = raw[offset : offset + size]
        frames.append(
            {
                "start": start,
                "inside": (start + end) / 2,
                "rgba_sha256": sha256(rgba).hexdigest(),
            }
        )
        start = end
    return {
        "name": name,
        "sha256": sha256(data).hexdigest(),
        "width": w,
        "height": h,
        "frames": frames,
    }


def regenerate(image, upstream):
    inputs = list(containers())
    timelines = capture(((data, 0, ()) for _, data in inputs), upstream)
    with TemporaryDirectory() as folder:
        decoder = Path(folder) / "gif"
        compile_decoder(image, decoder)
        images = []
        for (name, data), timeline in zip(inputs, timelines, strict=True):
            if timeline is None:
                raise ValueError(f"Rune could not scan {name}")
            images.append(record(decoder, name, data, timeline[0]))
    return {"rune": REVISION, "image": "0.25.10", "gif": "0.14.2", "images": images}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--upstream", type=Path, default=ROOT / ".research/rune")
    parser.add_argument(
        "--image", type=Path, help="Cargo-built image 0.25.10 rlib with GIF enabled"
    )
    args = parser.parse_args()
    if args.image is None:
        libs = list((ROOT / "build/upstream-todo/debug/deps").glob("libimage-*.rlib"))
        if len(libs) != 1:
            parser.error("provide the image dependency with --image")
        args.image = libs[0]
    report = json.dumps(regenerate(args.image, args.upstream), indent=2) + "\n"
    if args.check:
        if report != REFERENCE.read_text():
            raise SystemExit("GIF references differ")
    else:
        REFERENCE.write_text(report)
