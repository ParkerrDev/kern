"""Compile a bounded APNG decoder with RGBA8 output using the shared playback protocol."""

import argparse
from pathlib import Path

from native.stream.build import TARGETS
from rune.animated import protocol as wire
from rune.animated.build import part
from rune.paint.build import build

HERE = Path(__file__).resolve().parent


def source(*, png_disposal=False):
    side = wire.MAX_SIDE
    storage = f"""task {{
  buf header[{wire.REQUEST.size}];
  buf queries[{wire.TIME.size}];
  buf data[{wire.MAX_BYTES}];
  buf result[{wire.RESULT.size + wire.MAX_FRAMES * wire.TIME.size + wire.SAMPLE.size}];
  buf canvas[{side * side * 4}];
  buf compressed[{wire.MAX_BYTES}];
  buf inflated[{side * side * 4 + 15 * side // 8}];
  var depth;
  var color;
  var pixel_bits;
  var palette;
  var palette_size;
  var trns;
  var alphas;
  words crc_table[256];
  var size;
  var frames;
  var elapsed: f64;
  var screen_w;
  var screen_h;
  var pixel_budget;
  var packed;
"""
    png = (HERE / "png.kn").read_text()
    if png_disposal:
        png = png.replace("rune_draw(", "apng_draw(")
    else:
        storage += f"""  buf saved[{side * side * 4}];
  var saved_x;
  var saved_y;
  var saved_w;
  var saved_h;
"""
        png = (HERE / "restore.kn").read_text() + png
    return "\n".join(
        (
            (HERE / "passes.kn").read_text(),
            storage,
            (HERE / "inflate_storage.kn").read_text(),
            f"  proc frame_limit() {{ return {wire.MAX_FRAMES}; }}",
            f"  proc rune_pitch() {{ return {int(not png_disposal)}; }}",
            part("timeline"),
            part("scan"),
            part("read"),
            *((HERE / f"{name}.kn").read_text() for name in ("inflate", "filter", "samples")),
            png,
            "}",
            "",
        )
    )


def compile_task(path, target="x86_64", *, png_disposal=False):
    build(
        source(png_disposal=png_disposal),
        target,
        path,
        input_limit=wire.REQUEST.size + wire.MAX_BYTES + wire.TIME.size,
        output_limit=wire.GIF_OUTPUT,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target", choices=("x86_64", "aarch64", *TARGETS), default="x86_64"
    )
    parser.add_argument(
        "--png-disposal",
        action="store_true",
        help="use PNG disposal rules and the frame width for interlaced updates",
    )
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    compile_task(args.o, args.target, png_disposal=args.png_disposal)
