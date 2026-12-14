"""Build Rune's bounded linear-light image reducer."""

import argparse
from pathlib import Path

from native.stream.build import TARGETS
from rune.mips.protocol import MAX_SIDE, REQUEST, RESULT
from rune.paint.build import build

HERE = Path(__file__).resolve().parent
FULL = MAX_SIDE
COMPACT = 1024


def storage(side):
    if side not in (FULL, COMPACT):
        raise ValueError("unsupported image capacity")
    return 4 * (4 * side * side - 1) // 3


def source(side=FULL):
    arena = storage(side)
    paint = HERE.parent / "paint"
    # Keep one rounding rule at the image and renderer boundaries.
    alpha = (paint / "transfer.kn").read_text().split("  proc alpha_byte(", 1)[1]
    return "\n".join(
        (
            (HERE / "tables.kn").read_text(),
            "task {",
            f"  buf pixels[{arena}];",
            f"  buf header[{REQUEST.size}];",
            "  buf bins[4096];",
            "  words sums: f32[4];",
            f"  proc max_side() {{ return {side}; }}",
            (paint / "alpha.kn").read_text(),
            "  proc alpha_byte(" + alpha,
            *(
                (HERE / (name + ".kn")).read_text()
                for name in ("size", "transfer", "halve", "stream")
            ),
            "}",
            "",
        )
    )


def compile_mips(path, arch="x86_64", side=FULL):
    build(
        source(side),
        arch,
        path,
        input_limit=REQUEST.size + 4 * side**2,
        output_limit=RESULT.size + storage(side),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target", choices=("x86_64", "aarch64", "wasm32", *TARGETS), default="x86_64"
    )
    parser.add_argument(
        "--compact", action="store_true", help="limit images to 1024 per side"
    )
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    compile_mips(args.o, args.target, COMPACT if args.compact else FULL)
