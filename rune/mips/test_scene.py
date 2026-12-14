"""Replay mixed mip draws through the compiled Paint renderer and both clip encodings."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import ROOT, TARGETS
from rune.mips.build import COMPACT, compile_mips
from rune.mips.scene import prepare
from rune.paint.build import build, renderer
from rune.paint.scene import pack
from rune.paint.scenes import _paint, _scene
from rune.paint.test_coverage import execute


def draw(name, x=0, w=2, flags=0, mode=0):
    item = _paint(
        7, (x, 0, w, 2), params=(0, flags, mode), border=(0, 0, 1, 1), fill=(0, 0, 0, 1)
    )
    return dict(item, texture=name)


def scene():
    def tile(pair):
        return {"width": 8, "height": 8, "data": list(bytes.fromhex(pair)) * 32}

    frame = _scene(
        draw("bw"),
        draw("edge", 2),
        draw("bw", 4, flags=4),
        draw("bw", 6, mode=3),
        size=(8, 2),
    )
    frame["textures"] = {
        "bw": tile("000000ff ffffffff"),
        "edge": tile("ff000000 0000ffff"),
    }
    return frame


def invalid(cmd):
    frame = scene()

    def change(**fields):
        return dict(frame, primitives=[dict(draw("bw"), **fields)])

    for bad in [
        dict(frame, images={}),
        change(texture="missing"),
        change(uv=(1, 0, 0, 0)),
        change(params=(0, 1, 0, 0)),
        change(params=(0, 7, 0, 5)),
        change(params=(0, 7, 0.5, 1)),
        change(params=(0, 7, 0, -1)),
        change(params=(0, 7, 16, 0)),
        change(params=(0, 7, 32, 0)),
        change(params=(0, 7, 1, 0)),
        change(texture=None),
    ]:
        try:
            prepare(bad, cmd)
        except ValueError:
            continue
        raise AssertionError(bad)
    for fn in (lambda: pack(frame), lambda: prepare(frame, cmd, 8)):
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError("unresolved or overflowing atlas")


def test_scene():
    frame = scene()
    # Nearest hits the even (black) columns. Both 2x2 fitted and 1x1 repeated
    # images should be neutral grey. A hidden red texel must contribute no red.
    row = bytes.fromhex(
        "bcbcbcff bcbcbcff 0000bc80 0000bc80 000000ff 000000ff bcbcbcff bcbcbcff"
    )
    with TemporaryDirectory() as temp:
        exe, paint, path = (Path(temp) / f for f in ("mips", "paint", "scene.json"))
        path.write_text(json.dumps(frame))
        for arch, runner in TARGETS:
            compile_mips(exe, arch, COMPACT)
            cmd = [*runner, exe]
            build(renderer(compact=True)[0], arch, paint)
            invalid(cmd)
            result = prepare(frame, cmd, side=12)
            sizes = [p["uv"][2:] for p in result["primitives"]]
            if sizes != [(2, 2), (2, 2), (8, 8), (1, 1)] or frame != scene():
                raise AssertionError((arch, sizes))
            repeated = dict(
                frame, primitives=[draw("bw"), draw("bw", w=1.5), draw("bw")]
            )
            reused = prepare(repeated, cmd, side=2)
            if (
                len(reused["images"]["data"]) != 16
                or len({p["uv"] for p in reused["primitives"]}) != 1
            ):
                raise AssertionError("did not reuse the same texture level")
            for cpu in (False, True):
                packet = pack(result, cpu=cpu)
                execute([*runner, paint], packet, row * 2, (arch, cpu))
                if not runner:
                    args = [
                        sys.executable,
                        "-B",
                        "-m",
                        "rune.paint.scene",
                        path,
                        "--compact",
                        "--mips",
                        exe,
                    ]
                    if not cpu:
                        args.append("--native-clip")
                    external = subprocess.check_output(args, cwd=ROOT, timeout=15)
                    execute([paint], external, row * 2, ("CLI", cpu))
    print("Kern mip selection, atlas reuse and Paint pixels passed on both targets.")


if __name__ == "__main__":
    test_scene()
