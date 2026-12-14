"""Combine the pinned decoder, Rune timeline and Rune mip outputs, without Kern."""

import argparse
import json
import subprocess
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from struct import pack, unpack
from tempfile import TemporaryDirectory

from rune.animated import capture as timing
from rune.animated import gif_capture
from rune.apng import capture as apng
from rune.mips import capture as mips
from rune.webp import capture as webp

from .cases import REFERENCE, images, requests


def frames(rows, image, work):
    for codec, adapter in (("gif", gif_capture), ("apng", apng), ("webp", webp)):
        adapter.compile_decoder(image, work / codec)
    for codec, name, data, w, h, _, hashes in rows:
        raw = subprocess.check_output([work / codec], input=data, timeout=10)
        size = w * h * 4
        if raw[:8] != pack("<II", w, h) or len(raw) != 8 + size * len(hashes):
            raise ValueError(f"wrong decoded shape for {name}")
        for i, expected in enumerate(hashes):
            rgba = raw[8 + i * size : 8 + (i + 1) * size]
            if sha256(rgba).hexdigest() != expected:
                raise ValueError(f"unconfirmed reference frame for {name} at {i}")
            yield name, w, h, rgba


def chains(source, decoded):
    for first in range(0, len(decoded), 128):
        batch = decoded[first : first + 128]
        payload = pack("<I", len(batch)) + b"".join(
            pack("<III", w, h, 0) + rgba for _, w, h, rgba in batch
        )
        stream = BytesIO(mips.upstream(source, payload))
        for name, w, h, _ in batch:
            (depth,) = unpack("<I", stream.read(4))
            if depth != max(w, h).bit_length():
                raise ValueError(f"wrong mip count for {name}")
            pixels = bytearray()
            for _ in range(depth):
                raw = stream.read(8)
                if raw != pack("<II", w, h):
                    raise ValueError(f"wrong mip shape for {name}")
                pixels.extend(stream.read(4 * w * h))
                w, h = max(1, w // 2), max(1, h // 2)
            yield bytes(pixels)
        if len(stream.read()) != 256 * 4 + 255 * 6 + 256 * 2 + 65536:
            raise ValueError("unexpected trailing table length")


def digest(w, h, levels, timeline):
    ends, samples = timeline
    ids = sorted({i for i, _ in samples}) if samples else range(len(ends))
    result = sha256(pack("<4s5I", b"KAB1", w, h, len(ends), len(samples), len(ids)))
    for t in ends:
        result.update(pack("<d", t))
    for index, change in samples:
        result.update(pack("<IId", index, change is not None, change or 0.0))
    for i in ids:
        result.update(pack("<I", i))
    for i in ids:
        result.update(levels[i])
    return result.hexdigest()


def regenerate(source, image):
    rows = list(images())
    with TemporaryDirectory() as folder:
        decoded = list(frames(rows, image, Path(folder)))
    levels = list(chains(source, decoded))
    times = iter(
        timing.capture(
            (
                (data, plays, q)
                for _, _, data, _, _, stamps, _ in rows
                for _, plays, q in requests(stamps)
            ),
            source,
        )
    )
    results = {}
    offset = 0
    for _, name, data, w, h, stamps, _ in rows:
        group = levels[offset : offset + len(stamps)]
        row = {"source": sha256(data).hexdigest()}
        for label, _, _ in requests(stamps):
            timeline = next(times)
            if not timeline or len(timeline[0]) != len(group):
                raise ValueError(f"timeline mismatch for {name}")
            row[label] = digest(w, h, group, timeline)
        results[name] = row
        offset += len(group)
    return {"rune": timing.REVISION, "images": results}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--upstream", type=Path, default=Path(".research/rune"))
    cli.add_argument("--image", type=Path, required=True)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    report = (
        json.dumps(regenerate(args.upstream.resolve(), args.image.resolve()), indent=2)
        + "\n"
    )
    if args.check:
        if report != REFERENCE.read_text():
            raise SystemExit("playback references differ")
    else:
        REFERENCE.write_text(report)
