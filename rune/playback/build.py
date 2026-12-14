"""Link the existing Rune codecs, timeline and mip reducer into one Kern task."""

import argparse
import re
from pathlib import Path

from native.stream.build import TARGETS
from rune.animated import protocol as wire
from rune.animated.build import part
from rune.paint.build import build

from .protocol import BANK, OUTPUT

HERE = Path(__file__).resolve().parent


def read(name):
    return (HERE.parent / (name + ".kn")).read_text()


def splice(text, old, new):
    # Fail closed if a single-frame decoder changes its composition boundary.
    if text.count(old) != 1:
        raise ValueError(f"expected one playback hook at {old!r}")
    return text.replace(old, new)


def library(name):
    body, _ = read(name).split("  proc main() {")
    return body


def storage():
    side = wire.MAX_SIDE
    texels = side**2
    return f"""task {{
  buf header[{wire.REQUEST.size}];
  buf queries[{wire.TIME.size * wire.MAX_TIMES}];
  buf data[{wire.MAX_BYTES}];
  buf result[{wire.OUTPUT}];
  var size;
  var frames;
  var elapsed: f64;
  var screen_w;
  var screen_h;
  var pixel_budget;
  buf canvas[{4 * texels}];
  buf chosen[{wire.MAX_FRAMES}];
  buf ids[{wire.MAX_FRAMES * 4}];
  buf bank[{BANK}];
  var retained;
  var bank_end;
  buf bins[4096];
  words sums: f32[4];
  buf compressed[{wire.MAX_BYTES}];
  buf inflated[{4 * texels + 15 * side // 8}];
  var png_depth;
  var png_color;
  var pixel_bits;
  var png_palette_pos;
  var png_palette_size;
  var trns;
  var alphas;
  words crc_table[256];
  var png_packed;
  buf saved[{4 * texels}];
  var saved_x;
  var saved_y;
  var saved_w;
  var saved_h;
  buf maps[{3 * 4 * ((side + 3) // 4) ** 2 + 1024}];
  buf nearby[120];
  words colors_seen[2048];
  words widths[4];
  words kinds[4];
  words scales[4];
  words offsets[4];
  var map_pos;
  var group_budget;
  var prior_frame;
"""


def gif():
    body = part("lzw") + "\n" + library("animated/gif")
    body = splice(
        body, "  proc image_block(", read("playback/gif") + "\n  proc image_block("
    )
    body = splice(
        body,
        "composite(pos, palette, palette_size",
        "show_gif(pos, palette, palette_size",
    )
    # The three codecs never run together. Keep the original LZW budget
    # when storing one-byte indices in the shared input scratch buffer.
    body = body.replace("len(indices)", "(len(canvas) / 4)")
    return re.sub(r"\bindices\b", "compressed", body)


def png():
    restore = splice(
        read("apng/restore"),
        "      saved_x = x;",
        """      if retain(frames - 1 - remaining, 1) != 0 { return 64; }
      saved_x = x;""",
    )
    decoder = splice(
        library("apng/png"), "return rune_draw(n,", "return show_png(frame, n,"
    )
    body = "\n".join((read("apng/samples"), restore, read("playback/png"), decoder))
    # Keep PNG globals distinct from GIF and WebP local variable names.
    names = {
        "depth": "png_depth",
        "packed": "png_packed",
        "color": "png_color",
        "palette": "png_palette_pos",
        "palette_size": "png_palette_size",
    }
    return re.sub(
        r"\b(depth|packed|color|palette|palette_size)\b", lambda m: names[m[0]], body
    )


def webp():
    container = splice(
        library("webp/container"),
        "        count = count + 1;",
        """        if retain(count, alpha) != 0 { return 64; }
        count = count + 1;""",
    )
    parts = ("codes", "transform", "entropy", "lossless", "canvas")
    body = "\n".join([*(read("webp/" + name) for name in parts), container])
    # A decoded VP8L frame and a PNG payload each fit in 16 MiB.
    return re.sub(r"\bpixels\b", "compressed", body)


def reducer():
    # Address the current chain in the bank. Only the first reduction
    # of *each* chain reads straight-alpha input.
    transfer = splice(read("mips/transfer"), "var i = 0;", "var i = bank_end;")
    transfer = re.sub(r"\bsize\b", "limit", transfer)
    halve = read("mips/halve")
    if halve.count("src == 0") != 2:
        raise ValueError("expected both first-level filters")
    body = transfer + "\n" + halve.replace("src == 0", "src == bank_end")
    return re.sub(r"\bpixels\b", "bank", body)


def source():
    alpha = read("paint/transfer").split("  proc alpha_byte(")[1]
    return "\n".join(
        (
            read("apng/passes"),
            read("mips/tables"),
            storage(),
            part("lzw_storage"),
            read("apng/inflate_storage"),
            read("webp/codes_storage"),
            f"  proc frame_limit() {{ return {wire.MAX_FRAMES}; }}",
            f"  proc max_side() {{ return {wire.MAX_SIDE}; }}",
            "  proc side_limit() { return max_side(); }",
            "  proc rune_pitch() { return 1; }",
            part("timeline"),
            part("scan"),
            part("read"),
            read("paint/alpha"),
            "  proc alpha_byte(" + alpha,
            read("mips/size").split("  proc drawn_side(")[0],
            reducer(),
            read("playback/cache"),
            webp(),
            gif(),
            re.sub(r"\b(symbol|take|distance)\b", r"z_\1", read("apng/inflate")),
            read("apng/filter"),
            png(),
            read("playback/stream"),
            "}",
            "",
        )
    )


def compile_task(path, target="x86_64"):
    build(source(), target, path, input_limit=wire.INPUT, output_limit=OUTPUT)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--target", choices=("x86_64", "aarch64", *TARGETS), default="x86_64"
    )
    cli.add_argument("-o", type=Path, required=True)
    args = cli.parse_args()
    compile_task(args.o, args.target)
