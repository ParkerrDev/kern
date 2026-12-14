"""Replay native images and the Kern side of the two GPU experiments offline."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import ROOT, TARGETS
from rune.paint.build import build, unit
from rune.paint.capture import REVISION
from rune.paint.compare_images import (
    ALPHA_LIMIT,
    FORMAT,
    RGB_LIMIT,
    RMS_LIMIT,
    SHADERS,
    cases,
    scene,
)
from rune.paint.kits import image_packets
from rune.paint.replay import check, replay_images
from rune.paint.scene import pack


def evidence():
    docs = ROOT / "docs"
    original = json.loads((docs / "image-gpu.json").read_bytes())
    variant = json.loads((docs / "image-variant.json").read_bytes())
    if (
        original["shaders"] != SHADERS
        or variant["original_shaders"] != SHADERS
        or variant["shaders"] == SHADERS
        or original["renderer_sha256"] != variant["renderer_sha256"]
    ):
        raise AssertionError("incorrect shader or renderer provenance")
    expected = {}
    adapters = {d["adapter"]["device"] for d in original["devices"]}
    for report in original, variant:
        if (
            report["revision"] != REVISION
            or report["format"] != FORMAT
            or report["rgb_limit"] != RGB_LIMIT
            or report["alpha_limit"] != ALPHA_LIMIT
            or report["rms_limit"] != RMS_LIMIT
            or {d["adapter"]["device"] for d in report["devices"]} != adapters
            or len(report["devices"]) != len(adapters)
            or len(adapters) != 2
        ):
            raise AssertionError("unexpected GPU comparison parameters")
        for device in report["devices"]:
            for row, (name, frame) in zip(device["cases"], cases(), strict=True):
                data = pack(frame, cpu=False)
                size = frame["width"], frame["height"]
                digest = row["kern_sha256"]
                passed = (
                    row["max_rgb"] <= RGB_LIMIT
                    and row["max_alpha"] <= ALPHA_LIMIT
                    and row["rms_error"] <= RMS_LIMIT
                )
                if (
                    row["name"] != name
                    or row["size"] != list(size)
                    or row["input_sha256"] != sha256(data).hexdigest()
                    or expected.setdefault(name, (data, digest)) != (data, digest)
                    or passed != row["passed"]
                    or (report is variant and not passed)
                    or not 0
                    <= row["matching_pixels"]
                    <= size[0] * size[1] - row["outside_limits"]
                    or (row["outside_limits"] == 0)
                    != (row["max_rgb"] <= RGB_LIMIT and row["max_alpha"] <= ALPHA_LIMIT)
                ):
                    raise AssertionError(("inconsistent GPU result", name))
    return expected


def periods(cmd):
    # Powers of two retain exact fractional coordinates after the large shift.
    for mode in (3, 4):
        for flags in (0, 4):
            plain = scene(flags, mode, border=(0, 0, 1, 1))
            expected = check(cmd, "unit period", pack(plain))
            for x, y in ((700000, -700000), (-700000, 700000)):
                shifted = scene(flags, mode, border=(x, y, 1, 1))
                if check(cmd, "large period", pack(shifted)) != expected:
                    raise AssertionError((mode, flags, x, y))
            for w, h in ((0, 1), (1, -1)):
                empty = scene(flags, mode, border=(0, 0, w, h))
                if check(cmd, "empty tile", pack(empty)) != bytes(len(expected)):
                    raise AssertionError((mode, flags, w, h))


def test_images():
    packets, recorded = image_packets(), evidence()
    for arch, prefix in TARGETS:
        with TemporaryDirectory() as tmp:
            binary = Path(tmp) / "paint"
            build(unit(), arch, binary)
            cmd = [*prefix, binary]
            results = replay_images(cmd, packets)
            periods(cmd)
            for name, (data, digest) in recorded.items():
                if sha256(check(cmd, name, data)).hexdigest() != digest:
                    raise AssertionError((arch, name, "changed Kern pixels"))
            print(arch, len(recorded), "GPU inputs", results)


if __name__ == "__main__":
    test_images()
