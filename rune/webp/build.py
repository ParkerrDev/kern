"""Build the standalone VP8L decoder and animated WebP compositor."""

import argparse
from pathlib import Path

from native.stream.build import TARGETS
from rune.animated import protocol as wire
from rune.animated.build import part
from rune.paint.build import build

HERE = Path(__file__).resolve().parent


def source():
    side = wire.MAX_SIDE
    storage = f"""task {{
  buf header[{wire.REQUEST.size}];
  buf queries[{wire.TIME.size}];
  buf data[{wire.MAX_BYTES}];
  buf result[{wire.RESULT.size + wire.MAX_FRAMES * wire.TIME.size + wire.SAMPLE.size}];
  buf canvas[{4 * side**2}];
  buf pixels[{4 * side**2}];
  buf maps[{3 * 4 * ((side + 3) // 4) ** 2 + 1024}];
  buf nearby[120];
  words colors_seen[2048];
  words widths[4];
  words kinds[4];
  words scales[4];
  words offsets[4];
  var map_pos;
  var group_budget;
  var pixel_budget;
  var size;
  var frames;
  var elapsed: f64;
  var screen_w;
  var screen_h;
  var prior_frame;
"""
    return "\n".join(
        (
            storage,
            (HERE / "codes_storage.kn").read_text(),
            f"  proc frame_limit() {{ return {wire.MAX_FRAMES}; }}",
            f"  proc side_limit() {{ return {side}; }}",
            part("timeline"),
            part("scan"),
            part("read"),
            *(
                (HERE / f"{name}.kn").read_text()
                for name in (
                    "codes",
                    "transform",
                    "entropy",
                    "lossless",
                    "canvas",
                    "container",
                )
            ),
            "}",
            "",
        )
    )


def compile_task(path, target="x86_64"):
    build(
        source(),
        target,
        path,
        input_limit=wire.REQUEST.size + wire.MAX_BYTES + wire.TIME.size,
        output_limit=wire.GIF_OUTPUT,
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--target", choices=("x86_64", "aarch64", *TARGETS), default="x86_64"
    )
    cli.add_argument("-o", type=Path, required=True)
    args = cli.parse_args()
    compile_task(args.o, args.target)
