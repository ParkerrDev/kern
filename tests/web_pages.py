"""Check the compact multi-page renderer in Node and three browser engines."""

import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[0] = str(ROOT)

from rune.paint.build import build, renderer
from rune.paint.page_cases import scenes
from rune.paint.page_replay import digest, invalid, limits
from rune.paint.scene import pack
from tests.web_mips import replay


def transactions():
    for name, scene, expected in scenes():
        for cpu in (True, False):
            data = pack(scene, cpu=cpu, compact=True)
            yield (
                name + (" cpu" if cpu else " device"),
                data,
                expected[:4],
                [(len(expected) - 4, digest(expected[4:]))],
            )
    for name, packet, pixel in limits(True):
        yield name, packet, pixel, []
    for name, packet in invalid(True):
        yield name, packet, b"", []


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--browsers", action="store_true")
    args = cli.parse_args()
    with TemporaryDirectory() as folder:
        wasm = Path(folder) / "pages.wasm"
        build(renderer(compact=True, pages=True)[0], "wasm32", wasm)
        count = replay(wasm, transactions(), args.browsers)
        print(f"Compact Wasm pages passed {count} transactions and output limits")
