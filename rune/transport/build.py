"""Build the interactive Kern playback controller for a desktop target."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from native.stream import build
from rune.animated.build import part
from rune.animated.protocol import MAX_FRAMES

from .protocol import EVENTS, INPUT, OUTPUT

HERE = Path(__file__).resolve().parent


def source():
    shared, _ = part("timeline").split("  proc sample(")
    # Keep the shared binary search and floating-point floor. The cache
    # already holds cumulative frame ends, so there are no delays to append.
    shared = (
        shared[: shared.index("  proc append_delay(")]
        + shared[shared.index("  proc cycles(") :]
    )
    return "\n".join(
        (
            f"""task {{
  buf result[{12 + MAX_FRAMES * 8}];
  buf command[24];
  buf reply[{8 + EVENTS * 40}];
  var initialized;
  var base_time: f64;
  var base_frame: u64;
  var high_step;
  var low_step: u64;
  var deferred;
  var frames;
  var elapsed: f64;
  var rate: f32;
  var looping;
  var mode;
  var anchor: f64;
  var anchored;
  var origin: f64;
  var painted: f64;
  var media: f64;
  var instant;
  var budget: f64;
  var phase;
  var raw_origin: f64;
  var eff_origin: f64;
  var effective: f64;
  var deadline: f64;
  var prefetch;
  proc frame_limit() {{ return {MAX_FRAMES}; }}""",
            shared,
            *(
                (HERE / (name + ".kn")).read_text()
                for name in ("clock", "control", "pending", "stream")
            ),
            "}",
            "",
        )
    )


def compile_task(output, target="x86_64-linux"):
    with TemporaryDirectory() as work:
        task = Path(work) / "control.kn"
        task.write_text(source())
        build.build(
            task, output, target, input_limit=INPUT, output_limit=OUTPUT, session=True
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--target", choices=build.TARGETS, default="x86_64-linux")
    cli.add_argument("-o", type=Path, required=True)
    args = cli.parse_args()
    compile_task(args.o, args.target)
