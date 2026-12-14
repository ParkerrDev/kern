"""Losslessly capture moving frames from the original Todo app with no Kern input."""
import argparse
from collections import Counter
from hashlib import sha256
import json
import lzma
from pathlib import Path
import struct
import subprocess
import tempfile

from PIL import Image, ImageChops

from .snapshots import REVISION, environment, script, source_id

INDEX = Path(__file__).with_name("animation.json")
ROWS = INDEX.with_name("reflow.json")
FRAMES = 68
PRESS = 6
POINTS = {"toggle": (44, 98), "clear": (44, 58), "curves": (280, 175)}
EDITS = {"remove": (300, 58), "middle": (300, 98), "last": (300, 138), "add": (36, 175)}
RECT = struct.Struct("<4H")


def cases(rows=False):
    actions = EDITS if rows else POINTS
    durations = ((9, 0.15),) if rows else ((2, 0.03), (9, 0.15))
    for scale in (1, 2):
        for mode in ("default", "timed"):
            for action, point in actions.items():
                for ticks, hold in durations:
                    name = f"{scale}-{mode}-{action}-{ticks}"
                    yield name, scale, mode, point, ticks, hold


def taps(point, hold):
    events = script([point])
    events[0]["hold"] = hold
    return events


def capture(binary, folder, mode, events, scale):
    folder.mkdir()
    (folder / "taps.json").write_text(json.dumps(events))
    command = [binary, "--scene", mode, "--scale", str(scale), "--script", "taps.json",
               "--frames", str(FRAMES), "--out", "frames"]
    subprocess.run(command, cwd=folder, env=environment(), check=True, timeout=90,
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def read_frame(folder, number, scale):
    with Image.open(folder / "frames" / f"frame_{number:04}.png") as image:
        if image.size != (360*scale, 240*scale):
            raise ValueError("unexpected frame size")
        image = image.convert("RGBA")
    if image.getchannel("A").getextrema() != (255, 255):
        raise ValueError("expected opaque window")
    return image.convert("RGB")


def collect(root, code, rows=False):
    # Store the first frame and every distinct change from it, indexed
    # across both hold lengths. The SHA-256 includes all 68 decoded RGBA
    # frames in order, including duplicates. No candidate output is read.
    seen, traces = {}, {}
    archive = bytearray()
    codec = lzma.LZMACompressor(preset=3)
    checksum = sha256()

    def append(data):
        checksum.update(data)
        archive.extend(codec.compress(data))

    for name, scale, mode, point, ticks, hold in cases(rows):
        folder = root / name
        if json.loads((folder / "taps.json").read_bytes()) != taps(point, hold):
            raise ValueError("wrong motion script")
        digest, sequence = sha256(), []
        for i in range(FRAMES):
            image = read_frame(folder, i, scale)
            rgba = image.convert("RGBA").tobytes()
            digest.update(rgba)
            key = scale, mode, sha256(rgba).digest()
            if i == 0:
                base = image
            if key not in seen:
                seen[key] = len(seen)
                if i == 0:
                    delta = image.tobytes()
                else:
                    rect = ImageChops.difference(image, base).getbbox()
                    append(RECT.pack(*rect))
                    delta = ImageChops.subtract_modulo(image.crop(rect), base.crop(rect)).tobytes()
                append(delta)
            sequence.append(seen[key])
        traces[name] = dict(point=point, hold_ms=round(1000*hold), rgba_sha256=digest.hexdigest(),
                            frames=sequence)
    archive.extend(codec.flush())
    index = dict(revision=REVISION, source_sha256=code, fps=60, frame_count=FRAMES,
                 press=PRESS, unique=len(seen), data_sha256=checksum.hexdigest(), traces=traces)
    header = json.dumps({k: v for k, v in index.items() if k != "traces"}, indent=2)
    lines = [f'    "{name}": {json.dumps(row)}' for name, row in traces.items()]
    return header[:-2]+',\n  "traces": {\n'+',\n'.join(lines)+'\n  }\n}', archive


def load(rows=False):
    path = ROWS if rows else INDEX
    index = json.loads(path.read_bytes())
    return index, path.with_suffix(".xz").read_bytes()


def references(index, data, rows=False):
    # Stream one patch at a time and release it at the last reference.
    # The uncompressed reflow archive is much larger than the live data.
    decoder = lzma.LZMADecompressor(memlimit=64 << 20)
    checksum = sha256()
    uses = Counter(k for trace in index["traces"].values() for k in trace["frames"])

    def take(size):
        nonlocal data
        block = decoder.decompress(data, max_length=size)
        data = b""
        if len(block) != size:
            raise ValueError("truncated frame data")
        checksum.update(block)
        return block

    library = {}
    unique = 0
    for name, scale, mode, point, ticks, hold in cases(rows):
        item = index["traces"][name]
        if item["point"] != list(point) or item["hold_ms"] != round(1000*hold) or len(item["frames"]) != FRAMES:
            raise ValueError("wrong trace input")
        digest = sha256()
        for i, key in enumerate(item["frames"]):
            if key not in library:
                if key != unique:
                    raise ValueError("missing frame")
                if i == 0:
                    rect = (0, 0, 360*scale, 240*scale)
                else:
                    rect = RECT.unpack(take(RECT.size))
                x, y, r, b = rect
                if not 0 <= x < r <= 360*scale or not 0 <= y < b <= 240*scale:
                    raise ValueError("corrupt frame rectangle")
                size = 3*(r-x)*(b-y)
                library[key] = (rect, take(size))
                unique += 1
            rect, raw = library[key]
            uses[key] -= 1
            if uses[key] == 0:
                del library[key]
            x, y, r, b = rect
            patch = Image.frombytes("RGB", (r-x, b-y), raw)
            if i == 0:
                base = patch
            if key == item["frames"][0]:
                image = base
            else:
                image = base.copy()
                image.paste(ImageChops.add_modulo(base.crop(rect), patch), rect)
            rgba = image.convert("RGBA")
            digest.update(rgba.tobytes())
            yield name, i, rgba
        if digest.hexdigest() != item["rgba_sha256"]:
            raise ValueError(f"damaged {name} frames")
    if not decoder.eof and decoder.decompress(b"", max_length=1):
        raise ValueError("trailing patch")
    if not decoder.eof or decoder.unused_data or checksum.hexdigest() != index["data_sha256"]:
        raise ValueError("invalid animation archive")
    if library or unique != index["unique"]:
        raise ValueError("wrong frame count or trailing data")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--rows", action="store_true", help="use insertion and removal cases")
    args = parser.parse_args()
    rows = args.rows
    path = ROWS if rows else INDEX
    code = source_id(args.source)
    binary = args.binary.resolve(strict=True)
    with tempfile.TemporaryDirectory() as temp:
        for name, scale, mode, point, _, hold in cases(rows):
            capture(binary, Path(temp) / name, mode, taps(point, hold), scale)
        index, archive = collect(Path(temp), code, rows)
    if args.record:
        path.write_text(index+"\n")
        path.with_suffix(".xz").write_bytes(archive)
    expected, data = load(rows)
    if json.loads(index) != expected:
        raise ValueError("upstream Todo animation changed")
    print(sum(1 for _ in references(expected, data, rows)), "original RGBA frames at", REVISION)


if __name__ == "__main__":
    main()
