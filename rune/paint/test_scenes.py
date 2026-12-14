"""Exercise the standalone renderer with both packed clip conventions."""

import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from rune.harness import TARGETS
from rune.paint.build import build, unit
from rune.paint.capture import REVISION
from rune.paint.demo import scene as mark
from rune.paint.scene import HEADER, RECORD, pack
from rune.paint.scenes import ZERO, _paint, _scene, scenes, strips
from rune.paint.test_coverage import execute


def damaged(data, at, fmt, value):
    copy = bytearray(data)
    struct.pack_into("<" + fmt, copy, at, value)
    return copy


def rejects(corpus):
    limited = corpus["layer-limit"]
    records = limited["primitives"]
    yield pack(dict(limited, primitives=records[:-1]))
    yield pack(dict(limited, primitives=records[1:]))
    yield pack(dict(limited, primitives=[records[0], *records, records[-1]]))
    for field, value in [(16, 0.5), (18, 1), (19, 2), (19, 4), (7, -1), (6, 2)]:
        packet = pack(limited)
        yield damaged(packet, HEADER.size + 1 + 4 * field, "f", value)
    turn = corpus["layer-turn-quarter"]
    at = HEADER.size + len(turn["atlas"]["data"])
    for field, value in [
        (12, 1),
        (13, float("nan")),
        (14, 1000001),
        (15, float("inf")),
    ]:
        yield damaged(pack(turn), at + 4 * field, "f", value)
    project = corpus["layer-project-horizon"]
    for field, value in [(8, float("inf")), (11, 1.125), (19, 3.125)]:
        yield damaged(pack(project), at + 4 * field, "f", value)
    yield arena_case(corpus, 1025)
    yield arena_case(corpus, 1024, nested=True)
    packet = pack(corpus["raised-card"])
    for length in (0, 4, 12, 16, 39, 40, 41, 64, len(packet) - 1):
        yield packet[:length]
    yield packet + b"x"
    for offset, value in [(0, 1), (4, 0), (8, 4097), (12, 65537), (16, 0), (20, 2049)]:
        yield damaged(packet, offset, "I", value)
    for offset, value in [(24, 1.5), (28, -1), (32, float("nan")), (36, 0)]:
        yield damaged(packet, offset, "f", value)
    for kind in (7, 8, 9, 13, -1, 0.25):
        yield damaged(packet, len(packet) - RECORD.size + 17 * 4, "f", kind)
    by_kind = {
        s["primitives"][0]["params"][1]: s
        for s in corpus.values()
        if len(s["primitives"]) == 1
    }
    for kind, field, value in [
        (0, 2, 0),
        (0, 16, -1),
        (1, 18, -1),
        (2, 19, 0),
        (2, 20, -1),
        (3, 3, 0),
        (4, 23, -1),
        (5, 5, float("inf")),
        (10, 20, 0),
        (10, 21, 0),
        (11, 22, -1),
    ]:
        data = pack(by_kind[kind])
        yield damaged(data, len(data) - RECORD.size + field * 4, "f", value)
    data = pack(corpus["square"], cpu=False)
    for offset, value in [
        (112, 0x7C00),
        (116, 0xFC000000),
        (120, 128),
        (124, 0x4B800000),
    ]:
        yield damaged(data, len(data) - RECORD.size + offset, "I", value)


def arena_case(corpus, width, *, nested=False):
    # One output pixel sees a very large source. All four neighbors of
    # its inverse sample land on the two-by-two white square.
    scene = corpus["layer-affine-identity"]
    first, ink, _, end = scene["primitives"]
    layer = dict(
        first,
        rect=[0, 0, width, 1024],
        border=[1 / 2048, 0, 0, 1 / 1024],
        uv=[0.25, 0, 0, 0],
        clip=[0, 0, 1, 1],
    )
    square = dict(
        ink,
        rect=[511, 511, 2, 2],
        fill=[1] * 4,
        radii=[0] * 4,
        border=[0] * 4,
        clip=[0, 0, 2048, 1024],
    )
    items = [square]
    if nested:
        items = [dict(first, rect=[0, 0, 1, 1]), end, *items]
    return pack(
        dict(scene, width=1, height=1, clear=[0] * 4, primitives=[layer, *items, end])
    )


def work_boundary(cmd):
    # Every layer clears w*h texels and resolves one destination pixel.
    # 127*1024² + 8191*128 + 128 reaches the exact frame work cap.
    def layer(w, h):
        return _paint(
            8,
            (0, 0, w, h),
            params=(0, 0, 3),
            border=(1 / 8192, 0, 0, 1 / 8192),
            fill=(0, 0, 0, 1),
            clip=(0, 0, 1, 1),
        )

    end = _paint(9, ZERO, params=(0, 0, 0), fill=ZERO, border=ZERO)
    items = [layer(1024, 1024), end] * 127 + [layer(8191, 128), end]
    scene = _scene(*items, size=(1, 1))
    execute(cmd, pack(scene), bytes(4), "exact pixel budget", timeout=60)
    scene["clear"] = [0, 0, 0, 1]
    execute(cmd, pack(scene), b"", "one extra pixel", 64, timeout=60)


def invalid_turns(corpus):
    scene = corpus["layer-turn-quarter"]
    turn, ink, *tail = scene["primitives"]
    for bad in (
        dict(turn, turn=[0, 2, 2]),
        dict(turn, turn=[1, 2]),
        dict(turn, turn=[-1e-50, 1, 2]),
        dict(turn, turn=[True, 1, 2]),
        dict(turn, turn=[0.5, False, 1]),
        dict(turn, turn=[1, 2, 1000001]),
        dict(turn, uv=[float("nan"), 0, 0, 0]),
        dict(turn, border=[1, -1, 0, 0]),
        dict(turn, params=[0, 8, 0, 1]),
        dict(turn, params=[0, 8, 0, 2], turn=None),
        dict(ink, turn=[1, 2, 3]),
    ):
        try:
            pack(dict(scene, primitives=[bad, ink, *tail]))
        except ValueError:
            continue
        raise AssertionError(("adapter accepted invalid turn", bad))


def offset_checks(cmd, square):
    # A black rectangle makes the resolved alpha independent of sRGB.
    # The sample is half a pixel inside a four-pixel linear fade.
    p = square["primitives"][0]
    ink = dict(
        p, rect=[-2, -2, 6, 6], fill=[0, 0, 0, 1], clip=[0, 0, 2, 2], fade=[-4, 0, 0, 0]
    )
    for cpu, steps in [(False, 127), (True, 255)]:
        for i in (0, 1, 9, 13, 32, 52, 72, 104, 126, 127, 128, 192, 254, 255):
            if i > steps:
                continue
            ink["fade_origin"] = [-4 * i / steps, 0, 2, 2]
            scene = dict(square, width=1, height=1, primitives=[ink])
            payload = pack(scene, cpu=cpu)
            if payload[-8] != i:
                raise AssertionError(("packed offset", i, payload[-8]))
            alpha = min(255, int((0.125 + i / steps) * 255 + 0.5))
            execute(cmd, payload, bytes((0, 0, 0, alpha)), ("offset", steps, i))


def atlas_corner(cmd, square):
    # Read beyond the capacity of one pipe write and hit the last legal texel.
    w = h = 2048
    p = dict(
        square["primitives"][0],
        rect=[0, 0, 1, 1],
        params=[0, 2, 0, 1],
        fill=[0, 0, 0, 1],
        uv=[w - 1, h - 1, 0, 0],
    )
    atlas = {"width": w, "height": h, "data": bytes(w * h - 1) + b"\xff"}
    scene = dict(square, width=1, height=1, atlas=atlas, primitives=[p])
    data = pack(scene)
    execute(cmd, data, b"\0\0\0\xff", "last texel")
    execute(cmd, data[: HEADER.size + w * h - 1], b"", "short atlas", 64)
    p["uv"][0] = w
    execute(cmd, pack(scene), bytes(4), "outside atlas")


def test_scenes():
    fixture = json.loads((HERE / "frames.json").read_text())
    corpus = dict(scenes(), strips=strips(), mark=mark(), transforms=mark(True))
    if fixture["revision"] != REVISION or corpus.keys() != fixture["cases"].keys():
        raise AssertionError("recapture the scene corpus")
    invalid_turns(corpus)
    for arch, runner in TARGETS:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "paint"
            build(unit(), arch, path)
            cmd = [*runner, path]
            native = 0
            demos = {"mark": "paint.krs", "transforms": "transforms.krs"}
            for name, scene in corpus.items():
                packet = pack(scene)
                expected = fixture["cases"][name]
                if hashlib.sha256(packet).hexdigest() != expected["input_sha256"]:
                    raise AssertionError((name, "input changed"))
                if (
                    name in demos
                    and packet != (HERE.parents[1] / "docs" / demos[name]).read_bytes()
                ):
                    raise AssertionError((name, "published demo scene changed"))
                if "rgba_sha256" in expected:
                    rgba = subprocess.check_output(cmd, input=packet, timeout=15)
                    if hashlib.sha256(rgba).hexdigest() != expected["rgba_sha256"]:
                        raise AssertionError((arch, name, "frame digest mismatch"))
                    continue
                rgba = bytes.fromhex(expected["rgba"])
                execute(cmd, packet, rgba, name)
                instance = pack(scene, cpu=False)
                if instance[4:] == packet[4:] and name != "effect-on-canvas":
                    execute(cmd, instance, rgba, (name, "instance"))
                    native += 1
            execute(cmd, arena_case(corpus, 1024), b"\xff" * 4, "full layer arena")
            work_boundary(cmd)
            offset_checks(cmd, corpus["square"])
            atlas_corner(cmd, corpus["square"])
            for i, packet in enumerate(rejects(corpus)):
                execute(cmd, packet, b"", ("reject", i), 64)
            print(
                f"{arch} {len(corpus)} CPU scenes, {native} native clip replays, {i + 1} invalid streams"
            )


if __name__ == "__main__":
    test_scenes()
