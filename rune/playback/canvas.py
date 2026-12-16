"""Build compact Paint with a straight-alpha output for Canvas ImageData."""

import argparse
from pathlib import Path

from rune.paint.build import build, renderer


def source():
    text, _ = renderer(compact=True)
    entry = "  proc main() {"
    output = "    write(1, frame, 0, 4 * width * height);\n    return 0;"
    if text.count(entry) != 1 or text.count(output) != 1:
        raise ValueError("expected one final Paint frame write")
    convert = Path(__file__).with_suffix(".kn").read_text()
    text = text.replace(entry, convert + "\n" + entry)
    return text.replace(output, "    return canvas_output(width * height);")


def compile_task(path, target="wasm32"):
    build(source(), target, path)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--target", choices=("wasm32", "x86_64", "aarch64"), default="wasm32")
    cli.add_argument("-o", type=Path, required=True)
    args = cli.parse_args()
    compile_task(args.o, args.target)
