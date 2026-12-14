"""Control a cached animation with one JSON array per line on standard input."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from rune.animated import protocol as image
from rune.playback.protocol import unpack

from .player import Player
from .replay import host


def run(player, lines):
    for i, line in enumerate(lines, 1):
        fields = json.loads(line)
        if not isinstance(fields, list) or len(fields) not in (2, 3):
            raise ValueError(f"line {i} needs [wall_ns, action, optional value]")
        wall, action, *arg = fields
        if type(wall) is not int or not isinstance(action, str):
            raise ValueError(f"invalid timestamp or action at line {i}")
        state = player.update(action, *arg, wall_ns=wall)
        yield state._asdict()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("--kits", type=Path, default=Path.cwd())
    args = cli.parse_args()
    target, suffix = host()
    folder = args.kits / target
    try:
        with args.path.open("rb") as f:
            source = f.read(image.MAX_BYTES + 1)
        reply = subprocess.check_output(
            [folder / ("playback" + suffix)], input=image.pack(source), timeout=60
        )
        with Player(unpack(reply), [folder / ("control" + suffix)]) as player:
            for snapshot in run(player, sys.stdin):
                print(json.dumps(snapshot, allow_nan=False), flush=True)
    except (
        ValueError,
        OverflowError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
    ) as err:
        cli.error(str(err))


if __name__ == "__main__":
    main()
