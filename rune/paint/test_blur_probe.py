"""Replay the Kern outputs from the recorded shader comparison without a GPU."""

import json
import math
import struct
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from rune.harness import TARGETS
from rune.paint.build import blur_probe, build
from rune.paint.capture import REVISION
from rune.paint.compare_blur import ABSOLUTE, FORMAT, PEAK_FRACTION, SHADER, cases

HEADER = struct.Struct("<IIIf")
PIXEL = struct.Struct("<4f")


def run(cmd, packet, status=0, *, timeout=15):
    result = subprocess.run(
        cmd, input=packet, capture_output=True, timeout=timeout, check=False
    )
    if result.returncode != status or result.stderr or (status and result.stdout):
        raise AssertionError(
            (
                cmd,
                packet[:16].hex(),
                status,
                result.returncode,
                len(result.stdout),
                result.stderr,
            )
        )
    return result.stdout


def replay(cmd, rows):
    for row, (size, additive, sigma, pixels) in zip(rows, cases(), strict=True):
        packet = HEADER.pack(*size, additive, sigma) + struct.pack(
            f"<{len(pixels)}f", *pixels
        )
        peak = row["peak"]
        limit = min(ABSOLUTE, peak * PEAK_FRACTION)
        reduction = min(8, max(1, sigma / 3))
        reduced = any(math.ceil(n / reduction) < n for n in size)
        if (
            row["size"] != list(size)
            or row["additive"] is not additive
            or row["sigma"] != sigma
            or row["passes"] != (4 if reduced else 2)
            or sha256(packet).hexdigest() != row["input_sha256"]
            or not 0 < peak <= 1
            or not 0 <= row["rms_error"] <= row["max_error"] <= limit
        ):
            raise AssertionError(("inconsistent shader result", row))
        output = run(cmd, packet)
        if (
            len(output) != len(pixels) * 4
            or sha256(output).hexdigest() != row["kern_sha256"]
        ):
            raise AssertionError(("changed probe output", size, additive, sigma))
        for r, g, b, a in PIXEL.iter_unpack(output):
            if not (0 <= r <= a and 0 <= g <= a and 0 <= b <= a <= 1.000001):
                raise AssertionError(("invalid premultiplied pixel", r, g, b, a))
        if sigma == 0.001 and output != PIXEL.pack(1, 0.5, 0, 1):
            raise AssertionError(("identity or additive clamp failed", additive))


def impulse(cmd):
    # A unit-width Gaussian at the top edge loses mass above the canvas.
    # Compute its full 2D response without grouping taps or interpolating.
    w, h = 11, 6
    color = (0.25, 0.5, 0.75, 1.0)
    data = bytearray(w * h * PIXEL.size)
    PIXEL.pack_into(data, 4 * PIXEL.size, *color)
    output = run(cmd, HEADER.pack(w, h, 0, 1) + data)
    norm = math.fsum(math.exp(-i * i / 2) for i in range(-3, 4)) ** 2
    for index, pixel in zip(range(w * h), PIXEL.iter_unpack(output), strict=True):
        y, col = divmod(index, w)
        x = col - 4
        weight = math.exp(-(x * x + y * y) / 2) / norm if abs(x) <= 3 and y <= 3 else 0
        for channel, scale in zip(pixel, color, strict=True):
            if not math.isclose(channel, weight * scale, abs_tol=1e-7):
                raise AssertionError(("impulse", x, y, channel, weight * scale))


def full_pool(cmd):
    w, h = 1024, 512
    data = bytearray(w * h * PIXEL.size)
    PIXEL.pack_into(data, 0, 0.5, 0, 0.25, 0.75)
    PIXEL.pack_into(data, -PIXEL.size, 1, 0.5, 1, 1)
    if run(cmd, HEADER.pack(w, h, 0, 0.001) + data) != data:
        raise AssertionError("identity blur changed pixels at the pool limit")


def reduced_pool(cmd):
    # 252 * 4096 + 32 * 512 fills the pool. Only the last scratch texel
    # receives the impulse. Its footprint is fractional along the x axis.
    w, h, sigma = 252, 4096, 24
    color = (0.25, 0.5, 0.75, 1.0)
    data = bytearray(w * h * PIXEL.size)
    PIXEL.pack_into(data, -PIXEL.size, *color)
    output = run(cmd, HEADER.pack(w, h, 0, sigma) + data, timeout=45)
    if len(output) != len(data) or any(memoryview(output)[: -128 * w * PIXEL.size]):
        raise AssertionError("unexpected extent of wide corner impulse")

    # Integrate one source pixel, apply the normalized center tap, then
    # interpolate toward transparent black beyond the last texel.
    weight = 1.0
    for scale in (w / 32, h / 512):
        width = math.sqrt(sigma**2 - (scale**2 - 1) / 4) / scale
        radius = math.ceil(3 * width)
        norm = math.fsum(
            math.exp(-0.5 * (i / width) ** 2) for i in range(-radius, radius + 1)
        )
        weight *= (0.5 + 0.5 / scale) / (scale * norm)
    for value, channel in zip(
        PIXEL.unpack_from(output, -PIXEL.size), color, strict=True
    ):
        if not math.isclose(value, channel * weight, rel_tol=1e-5):
            raise AssertionError(("wide corner impulse", value, channel * weight))


def invalid_packets():
    valid = HEADER.pack(1, 1, 0, 1) + bytes(PIXEL.size)
    yield valid[:15]
    yield valid[:-1]
    yield valid + b"x"
    yield HEADER.pack(0, 1, 0, 1)
    yield HEADER.pack(1, 0, 0, 1)
    yield HEADER.pack(1, 1, 2, 1) + bytes(PIXEL.size)
    for sigma in (0, -1, math.nan, math.inf):
        yield HEADER.pack(1, 1, 0, sigma) + bytes(PIXEL.size)
    yield HEADER.pack(174763, 3, 0, 1) + bytes(524289 * PIXEL.size)
    # 471 * 2095 + 118 * 524 exceeds the pool by one pixel.
    yield HEADER.pack(471, 2095, 0, 12) + bytes(471 * 2095 * PIXEL.size)
    yield HEADER.pack(0xFFFFFFFF, 0xFFFFFFFF, 0, 1)


def test_blur_probe():
    report = json.loads((ROOT / "docs/blur.json").read_bytes())
    rows = report["cases"]
    if (
        report["revision"] != REVISION
        or report["shader_sha256"] != SHADER
        or report["format"] != FORMAT
        or report["absolute"] != ABSOLUTE
        or report["peak_fraction"] != PEAK_FRACTION
        or len(rows) != 24
    ):
        raise AssertionError("unexpected blur comparison")
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "probe"
            build(blur_probe(), arch, path)
            cmd = [*runner, path]
            replay(cmd, rows)
            impulse(cmd)
            full_pool(cmd)
            reduced_pool(cmd)
            for count, packet in enumerate(invalid_packets(), 1):
                run(cmd, packet, 64)
            print(
                f"{arch} {len(rows)} blur hashes, edge impulse, direct and reduced "
                f"pool limits and {count} rejections"
            )


if __name__ == "__main__":
    test_blur_probe()
