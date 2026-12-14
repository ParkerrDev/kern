"""Inspect a timing stream or extract one straight-alpha RGBA frame from a GIF."""

import argparse
import json
import subprocess
from pathlib import Path

from . import protocol


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument("--plays", type=int, default=0, help="total plays, zero to repeat")
    cli.add_argument("--at", type=float, nargs="+", default=[], help="times in seconds")
    cli.add_argument("--rgba", type=Path, help="new output file for a single GIF frame")
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--timing", type=Path, help="compiled timing program")
    mode.add_argument("--gif", type=Path, help="compiled GIF program")
    args = cli.parse_args()
    if args.gif and (not args.rgba or len(args.at) != 1):
        cli.error("--gif requires --rgba and exactly one time")
    if args.timing and args.rgba:
        cli.error("--rgba requires --gif")
    try:
        with args.file.open("rb") as f:
            packet = protocol.pack(f.read(protocol.MAX_BYTES + 1), args.plays, args.at)
        program = (args.timing or args.gif).resolve(strict=True)
        output = subprocess.check_output([program], input=packet, timeout=60)
        if args.gif:
            image = protocol.frame(output)
            with args.rgba.open("xb") as f:
                f.write(image.rgba)
            report = dict(zip(image._fields[:-1], image[:-1], strict=True))
        else:
            ends, samples = protocol.unpack(output)
            report = {"ends": ends, "samples": samples}
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
