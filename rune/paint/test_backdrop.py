"""Replay backdrop scenes, invalid inputs and the CPU side of the Vulkan comparison."""

import json
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import ROOT, TARGETS
from rune.paint import compare_backdrop as gpu
from rune.paint.backdrop_cases import _panel
from rune.paint.build import build, unit
from rune.paint.replay import check, replay_backdrop
from rune.paint.scene import HEADER, RECORD, pack
from rune.paint.scenes import ZERO, _paint, _scene
from rune.paint.test_scenes import damaged


def invalid():
    scene = _scene(_panel(2, matrix=[0] * 20))
    sample = pack(scene)
    atlas = HEADER.size + len(scene["atlas"]["data"])
    start = atlas + 8
    matrix = start + RECORD.size
    plain = pack(_scene(_panel(2)))[start:]
    bad = {}
    for tag in (b"KRS1", b"KRS2", b"KRS3", b"KRI1", b"KRI2"):
        bad[tag.decode()] = tag + sample[4:atlas] + plain
    for tag in (b"KRS4", b"KRI3"):
        page = bytes.fromhex("01000000 01000000 00000000")
        bad[tag.decode()] = tag + sample[4:atlas] + page + plain
    for name, field, value in (
        ("negative sigma", 16, -1),
        ("sigma overflow", 16, 1000001),
        ("nonfinite sigma", 16, float("nan")),
        ("fractional flag", 18, 0.5),
        ("unknown flag", 18, 2),
        ("zero scale", 19, 0),
        ("negative scale", 19, -1),
        ("nonfinite coefficient", 32, float("inf")),
        ("nonfinite bias", 51, float("nan")),
        ("coefficient overflow", 38, -1000001),
    ):
        bad[name] = bytes(damaged(sample, start + field * 4, "f", value))
    bad["missing matrix"] = sample[:matrix]
    bad["short matrix"] = sample[:-1]
    bad["trailing matrix"] = bytes(damaged(sample, start + 72, "f", 0))
    bad["missing page height"] = bytes(damaged(sample, atlas, "I", 1))
    bad["missing page width"] = bytes(damaged(sample, atlas + 4, "I", 1))
    image = _paint(7, fill=(0, 0, 0, 1), uv=(0, 0, 1, 1))
    bad["absent image"] = (
        sample[:start]
        + pack(dict(_scene(image), images={"width": 1, "height": 1, "data": [0] * 4}))[
            -RECORD.size :
        ]
    )
    return bad


def evidence():
    report = json.loads((ROOT / "docs/backdrop-gpu.json").read_bytes())
    if (
        report["revision"] != gpu.REVISION
        or report["shaders"] != gpu.SHADERS
        or report["format"] != gpu.FORMAT
        or report["pyramid_format"] != gpu.PYRAMID
        or report["rgb_limit"] != gpu.RGB_LIMIT
        or report["alpha_limit"] != gpu.ALPHA_LIMIT
        or report["rms_limit"] != gpu.RMS_LIMIT
    ):
        raise AssertionError("unexpected shader or tolerance")
    devices = report["devices"]
    if len(devices) != 2 or len({d["adapter"]["device"] for d in devices}) != 2:
        raise AssertionError("expected two distinct adapters")
    expected = {}
    for name, frame in gpu.cases():
        packet = pack(frame, cpu=False)
        size = [frame["width"], frame["height"]]
        plan = gpu.Plan(size, frame["primitives"][-1])
        for device in devices:
            row = device["cases"][len(expected)]
            if (
                row["name"] != name
                or row["size"] != size
                or row["input_sha256"] != sha256(packet).hexdigest()
                or row["levels"] != plan.depth + 1
                or row["coarse_weight"] != plan.share
                or not 0 <= row["matching_pixels"] <= size[0] * size[1]
                or not 0 <= row["max_rgb"] <= gpu.RGB_LIMIT
                or not 0 <= row["max_alpha"] <= gpu.ALPHA_LIMIT
                or not 0 <= row["rms_error"] <= gpu.RMS_LIMIT
                or row["outside_limits"]
                or not row["passed"]
            ):
                raise AssertionError(("inconsistent GPU comparison", name))
        a, b = (d["cases"][len(expected)] for d in devices)
        if a["kern_sha256"] != b["kern_sha256"]:
            raise AssertionError(("different CPU frames", name))
        expected[name] = packet, a["kern_sha256"]
    if any(len(d["cases"]) != len(expected) for d in devices):
        raise AssertionError("unexpected GPU cases")
    return expected


def isolated(cmd, cpu):
    # Two constant bias matrices must survive layer planning in record order.
    rect = (0, 0, 8, 4)
    layer = _paint(8, ZERO, params=(0, 0, 0), border=ZERO, fill=(0, 0, 0, 1))
    end = _paint(9, ZERO, fill=ZERO, border=ZERO)

    def tint(left, color):
        matrix = [v for c in color for v in (0, 0, 0, 0, c)]
        return _panel(4, (left, 0, 4, 4), matrix=matrix)

    a = tint(0, (1, 0, 0, 1))
    b = tint(4, (0, 0, 1, 1))
    frame = _scene(layer, a, b, end, size=rect[2:])
    actual = check(cmd, "isolated matrices", pack(frame, cpu=cpu))
    if actual != (bytes.fromhex("ff0000ff") * 4 + bytes.fromhex("0000ffff") * 4) * 4:
        raise AssertionError("layer matrix order")
    # A uniform opaque source must stay opaque inside an isolated layer.
    red = _paint(0, rect, border=ZERO, fill=(1, 0, 0, 1))
    frame = _scene(layer, red, _panel(5, rect), end, size=rect[2:])
    actual = check(cmd, "isolated capture", pack(frame, cpu=cpu))
    if actual != bytes.fromhex("ff0000ff") * 32:
        raise AssertionError("backdrop read the wrong surface")


def test_backdrop():
    from rune.paint.kits import backdrop_packets

    batch = backdrop_packets()
    expected = evidence()
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            binary = Path(tmp) / "paint"
            build(unit(), arch, binary)
            command = [*runner, binary]
            replay_backdrop(command, batch)
            for cpu in (False, True):
                isolated(command, cpu)
            for name, (packet, digest) in expected.items():
                if sha256(check(command, name, packet)).hexdigest() != digest:
                    raise AssertionError((arch, name))
            print(
                arch,
                len(batch["checks"]),
                "backdrops per mode,",
                len(expected),
                "GPU inputs",
            )


if __name__ == "__main__":
    test_backdrop()
