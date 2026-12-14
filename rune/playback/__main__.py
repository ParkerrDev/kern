"""Cache all frames, or just the distinct frames selected by the requested times."""

import argparse
import json
import subprocess
from pathlib import Path

from rune.animated import protocol as wire

from .protocol import unpack


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument("--decoder", required=True, type=Path)
    cli.add_argument(
        "--at", type=float, nargs="+", default=[], help="seconds from start"
    )
    cli.add_argument("--plays", type=int, default=0, help="total plays, zero to repeat")
    cli.add_argument("-o", type=Path, help="new file to hold the complete KAB1 reply")
    args = cli.parse_args()
    try:
        with args.file.open("rb") as file:
            request = wire.pack(file.read(wire.MAX_BYTES + 1), args.plays, args.at)
        reply = subprocess.check_output(
            [args.decoder.resolve()], input=request, timeout=60
        )
        cache = unpack(reply)
        if len(cache.samples) != len(args.at):
            raise ValueError("wrong sample count")
        if args.o:
            with args.o.open("xb") as output:
                output.write(reply)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        cli.error(str(error))
    print(
        json.dumps(
            {
                "frames": len(cache.ends),
                "retained": cache.ids,
                "samples": cache.samples,
                "levels": len(cache.layout),
                "pixel_bytes": len(cache.pixels),
            }
        )
    )


if __name__ == "__main__":
    main()
