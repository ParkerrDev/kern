"""Verify the palette measurements, assembly sizes and historical controls."""
import argparse
from pathlib import Path

from palette import BASE, COPIES, NAMES, SRC, modules, sources
from stack_frames_report import verify_archive
from swizzle_report import paired_tables

ARCHIVE = SRC / "history/palette"
DIGESTS = {
    "tiers": "6f19d522c8dbd6e328eee9a64b6e279b48ba2f777c5f21df1cad9322ab69ad92",
    "scene": "2bc70d4cfdc405f18f1645543748018a65a46620aa3a29bb5bae2ded17fd94b3",
    "wide": "9246525e6a5b0a1d485fbb38e6c1880a603f6bf858320cdbf08031dc984c9fc0",
}
PAIRS = (("Dot","Stack"), ("AS dot","AS shift"), ("Dot","AS dot"),
         ("Portable dot","Portable"), ("AS portable dot","AS portable"),
         ("Portable dot","AS portable dot"), ("Q15 dot","Stack Q15"),
         ("AS Q15 dot","AS all"), ("Q15 dot","AS Q15 dot"),
         ("Dot","Copy"), ("AS dot","AS copy"))


def published():
    verify_archive(ARCHIVE, DIGESTS, NAMES, COPIES, PAIRS, BASE, NAMES[6:-2], SRC / "palette.md")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=Path, default=ARCHIVE)
    args = cli.parse_args()
    _, hashes = modules()
    print(*paired_tables(args.input, hashes, sources(), NAMES, PAIRS), sep="\n\n")
