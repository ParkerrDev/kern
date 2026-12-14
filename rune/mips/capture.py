"""Capture the pinned Rune image crate's CPU mip chains and level selections.

Run python3 -B -m rune.mips.capture --check from a Kern checkout with Rune
at .research/rune. Recapture needs symlinks and the recorded Rust toolchain.
A temporary workspace adds one private test module. All
mip, storage and transfer operations come from the original Rune crates.
"""

import argparse
import json
import struct
import subprocess
from hashlib import sha256, shake_256
from io import BytesIO
from math import inf, isnan, nan
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"
REFERENCE = HERE / "reference.json"
WORK = ROOT / "build/mips/oracle"


def workspace(source, work, adapter=HERE / "oracle.rs"):
    # Mirror only directories on the route to the new test. Cargo's locked
    # dependency graph and all other source files stay in the original tree.
    base = Path("crates/rune-image/src")
    for relative in (Path("."), Path("crates"), base.parent, base, base / "mips"):
        dest = work / relative
        dest.mkdir(exist_ok=True)
        for path in (source / relative).iterdir():
            entry = relative / path.name
            if path.name in (".git", "target") or entry in (
                base / "mips.rs",
                base / "mips/kern_capture.rs",
                base.parent / "input.bin",
                base.parent / "output.bin",
                base / "mips",
                *base.parents,
                base,
            ):
                continue
            (dest / path.name).symlink_to(path, target_is_directory=path.is_dir())
    (work / base / "mips.rs").write_bytes(
        (source / base / "mips.rs").read_bytes() + b"\n#[cfg(test)] mod kern_capture;\n"
    )
    (work / base / "mips/kern_capture.rs").write_bytes(adapter.read_bytes())
    return work / base.parent / "Cargo.toml"


def upstream(source, payload, *, adapter=HERE / "oracle.rs"):
    def git(*args):
        return subprocess.check_output(["git", "-C", source, *args], text=True).strip()

    if git("rev-parse", "HEAD") != REVISION or git("status", "--porcelain"):
        raise ValueError("expected a clean Rune checkout at " + REVISION)
    WORK.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=WORK) as folder:
        scratch = Path(folder)
        manifest = workspace(source, scratch, adapter)
        data, result = manifest.parent / "input.bin", manifest.parent / "output.bin"
        data.write_bytes(payload)
        subprocess.run(
            [
                "cargo",
                "test",
                "--profile",
                "dev",
                "--jobs",
                "1",
                "--locked",
                "--no-default-features",
                "--features",
                "png",
                "--lib",
                "--manifest-path",
                manifest,
                "--target-dir",
                WORK / "target",
                "--",
                "--exact",
                "mips::kern_capture::capture",
            ],
            cwd=ROOT,
            check=True,
            timeout=360,
        )
        return result.read_bytes()


def cases():
    """Deterministic straight sRGB RGBA8 inputs, including both sides of the lazy cutoff."""
    yield "single", 1, 1, bytes.fromhex("a5ff1381")
    yield "checker", 2, 2, bytes.fromhex("000000ff ffffffff ffffffff 000000ff")
    yield "hidden", 2, 2, bytes.fromhex("ff000000 00ff0000 0000ffff ffffff00")
    yield "edge", 3, 1, bytes.fromhex("ff0000ff 00ff00ff 0000ffff")
    for name, w, h, alpha in (
        ("clear", 7, 5, 0),
        ("faint", 8, 8, 1),
        ("translucent", 17, 9, 127),
        ("almost", 6, 4, 254),
        ("opaque", 16, 16, 255),
        ("odd-opaque", 11, 7, 255),
        ("odd-width", 9, 8, None),
        ("odd-height", 8, 9, None),
        ("portrait", 1, 257, None),
        ("strip", 1024, 1, None),
        ("thin", 2, 63, None),
        ("ramp", 16, 16, bytes(range(256))),
        ("lazy", 256, 256, None),
        ("eager", 257, 257, None),
    ):
        rgba = bytearray(shake_256(name.encode("ascii")).digest(4 * w * h))
        if isinstance(alpha, int):
            rgba[3::4] = bytes([alpha]) * (w * h)
        elif alpha is not None:
            rgba[3::4] = alpha
        yield name, w, h, bytes(rgba)


def selections(w, h):
    yield "linear", w, h, 8192
    yield "linear", w // 2, h // 2, 8192
    yield "linear", w // 2 + 0.125, h // 2, 8192
    yield "linear", w / 4, h / 8, 8192
    yield "linear", -2.5, 0.0, 8192
    yield "linear", nan, 1.0, 8192
    yield "linear", inf, -inf, 8192
    yield "linear", w * 2, h * 2, 3
    yield "nearest", 1, 1, 8192
    yield "nearest", 1, 1, 7
    yield "nearest", w, h, 0


def encode(fixtures):
    data = BytesIO()
    data.write(struct.pack("<I", len(fixtures)))
    for name, w, h, rgba in fixtures:
        if len(rgba) != 4 * w * h:
            raise ValueError(f"{name}: invalid byte count")
        queries = list(selections(w, h))
        data.write(struct.pack("<III", w, h, len(queries)))
        data.write(rgba)
        for mode, x, y, limit in queries:
            data.write(
                struct.pack("<IffI", {"linear": 1, "nearest": 2}[mode], x, y, limit)
            )
    return data.getvalue()


def number(x):
    if isnan(x):
        return "NaN"
    return {inf: "Infinity", -inf: "-Infinity"}.get(x, x)


def decode_frame(data, w, h, rgba):
    (count,) = struct.unpack("<I", data.read(4))
    if count != max(w, h).bit_length():
        raise ValueError("unexpected chain length")
    levels, queries = [], []
    for level in range(count):
        width, height = struct.unpack("<II", data.read(8))
        if (width, height) != (max(1, w >> level), max(1, h >> level)):
            raise ValueError("unexpected level dimensions")
        size = 4 * width * height
        pixels = data.read(size)
        if len(pixels) != size:
            raise ValueError("short level")
        levels.append(
            {"width": width, "height": height, "sha256": sha256(pixels).hexdigest()}
        )
    for mode, x, y, limit in selections(w, h):
        level, width, height = struct.unpack("<III", data.read(12))
        if (width, height) != (levels[level]["width"], levels[level]["height"]):
            raise ValueError("invalid selected level dimensions")
        queries.append(
            {
                "filter": mode,
                "drawn": [number(x), number(y)],
                "limit": limit,
                "level": level,
                "width": width,
                "height": height,
            }
        )
    return {
        "width": w,
        "height": h,
        "input_sha256": sha256(rgba).hexdigest(),
        "levels": levels,
        "selections": queries,
    }


def capture():
    fixtures = list(cases())
    data = BytesIO(upstream(ROOT / ".research/rune", encode(fixtures)))
    results = {name: decode_frame(data, w, h, raw) for name, w, h, raw in fixtures}
    tables = data.read()
    if len(tables) != 256 * 4 + 255 * 6 + 256 * 2 + 65536:
        raise ValueError("unexpected transfer table size")
    return {
        "revision": REVISION,
        "rustc": subprocess.check_output(
            ["rustc", "--version"], text=True, cwd=ROOT
        ).strip(),
        "tables_sha256": sha256(tables).hexdigest(),
        "cases": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="compare against the checked-in capture"
    )
    args = parser.parse_args()
    result = capture()
    text = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.check:
        if REFERENCE.read_text() != text:
            raise SystemExit("Rune mip reference or toolchain differs")
    else:
        REFERENCE.write_text(text)
    print(f"{len(result['cases'])} Rune mip chains captured")
