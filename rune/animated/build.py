"""Compile the image timing or GIF frame task with an optional desktop host."""

import argparse
from pathlib import Path

from native.stream.build import TARGETS
from rune.paint.build import build

from . import protocol as wire

HERE = Path(__file__).resolve().parent


def part(name):
    return (HERE / f"{name}.kn").read_text()


def source(gif=False):
    queries = 1 if gif else wire.MAX_TIMES
    storage = [
        f"  buf header[{wire.REQUEST.size}];",
        f"  buf data[{wire.MAX_BYTES}];",
        f"  buf queries[{queries * wire.TIME.size}];",
        f"  buf result[{wire.RESULT.size + wire.MAX_FRAMES * wire.TIME.size + queries * wire.SAMPLE.size}];",
        "  var size;",
        "  var frames;",
        "  var elapsed: f64;",
    ]
    code = [
        f"  proc frame_limit() {{ return {wire.MAX_FRAMES}; }}",
        part("timeline"),
        part("scan"),
        part("read"),
    ]
    if gif:
        storage.extend(
            (
                "  var screen_w;",
                "  var screen_h;",
                "  var pixel_budget;",
                f"  buf indices[{wire.MAX_SIDE**2}];",
                f"  buf canvas[{4 * wire.MAX_SIDE**2}];",
                part("lzw_storage"),
            )
        )
        code.extend(
            (
                f"  proc max_side() {{ return {wire.MAX_SIDE}; }}",
                part("lzw"),
                part("gif"),
            )
        )
    else:
        code.append(part("stream"))
    return "\n".join(("task {", *storage, *code, "}", ""))


def compile_task(path, target="x86_64", gif=False):
    limit = wire.REQUEST.size + wire.MAX_BYTES + wire.TIME.size if gif else wire.INPUT
    build(
        source(gif),
        target,
        path,
        input_limit=limit,
        output_limit=wire.GIF_OUTPUT if gif else wire.OUTPUT,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target", choices=("x86_64", "aarch64", "wasm32", *TARGETS), default="x86_64"
    )
    parser.add_argument(
        "--gif", action="store_true", help="decode the frame at a single time"
    )
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    compile_task(args.o, args.target, args.gif)
