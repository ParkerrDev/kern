"""Capture Todo's two Inter styles using the pinned Rune text system."""
import argparse
import io
import json
import os
from hashlib import sha256
from itertools import product
from pathlib import Path
import random
import struct
import subprocess

from rune.paint.capture import REVISION

HERE = Path(__file__).resolve().parent
ATLAS = HERE / "glyphs.json"
CAPTIONS = ("Write the view", "Run it headless", "Ship it", "Todo ",
            "Remove", "Add a todo", "Timed curves")
DIGITS = "0123456789"


def check_source(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", root, *args], text=True).strip()
    if git("rev-parse", "HEAD") != REVISION:
        raise ValueError("wrong Rune revision")
    paths = ["crates/rune/assets", "crates/rune-core", "crates/rune-text",
             "crates/rune-ref", "crates/rune-paint", "Cargo.toml", "Cargo.lock"]
    if git("status", "--porcelain", "--", *paths):
        raise ValueError("modified Rune inputs")


def build(root, deps, target):
    check_source(root)
    assets = root / "crates/rune/assets"
    flags = ["-L", f"dependency={deps}", "-C", "codegen-units=1", "-C", "debuginfo=0"]
    for name in ("rune_text", "rune_core"):
        libs = list(deps.glob(f"lib{name}-*.rlib"))
        if len(libs) != 1:
            raise ValueError(f"expected one compiled {name} under {deps}")
        flags.extend(["--extern", f"{name}={libs[0]}"])
    env = dict(os.environ, RUNE_ASSETS=str(assets), CARGO_TARGET_DIR=str(target),
               CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags))
    subprocess.run(["cargo", "build", "--offline", "--locked", "-j1"], env=env,
                   check=True, cwd=HERE / "oracle")
    return target / "debug/todo-glyphs"


def read(binary, names):
    result = {}
    for offset in range(0, len(names), 512):
        batch = names[offset:offset + 512]
        pipe = io.BytesIO(subprocess.check_output([binary, *batch], timeout=30))
        for name in batch:
            count, raw = map(int, pipe.readline().split())
            width = struct.unpack("<f", struct.pack("<I", raw))[0] * 2048
            if not width.is_integer():
                raise ValueError("non-integral advance")
            glyphs = []
            for _ in range(count):
                _, x, y, w, h = map(int, pipe.readline().split())
                data = pipe.read(w*h)
                if len(data) != w*h or not 1 <= max(w, h) <= 32:
                    raise ValueError("invalid glyph")
                glyphs.append((x, y, w, h, data.hex()))
            result[name] = int(width), glyphs
        if pipe.read():
            raise ValueError("trailing glyph data")
    return result


def capture(binary, assets):
    variants = [f"{q}:{d}" for d in DIGITS for q in range(4)]
    pairs = ["".join(pair) for pair in product(DIGITS, repeat=2)]
    raw = read(binary, [*CAPTIONS, *DIGITS, *variants, *pairs])
    widths = {s: v[0] for s, v in raw.items()}
    # Inter advances and pair adjustments are exact multiples of 1/2048 px.
    kern = {ab: widths[ab] - widths[ab[0]] - widths[ab[1]] for ab in pairs}
    masks = []

    def run(name):
        quads = []
        for x, y, *mask in raw[name][1]:
            if mask not in masks:
                masks.append(mask)
            quads.append([x, y, masks.index(mask)])
        return quads

    runs = {s: run(s) for s in CAPTIONS}
    digits = [run(name) for name in variants]
    if any(len(one) != 1 for one in digits):
        raise ValueError("expected one quad per digit")
    rng = random.Random(3049)
    numbers = pairs + ["4294967295", "1234567890", "987654321", "777777777"]
    numbers += [str(rng.randrange(4, 1 << 32)) for _ in range(2048)]
    prefix = "Todo "
    for text, (width, actual) in read(binary, [prefix+n for n in numbers]).items():
        expected = raw[prefix][1].copy()
        pen = widths[prefix]
        last = ""
        for digit in text[len(prefix):]:
            pen += kern.get(last + digit, 0)
            x, phase = divmod((pen + 260) // 512, 4)
            ((dx, y, *mask),) = raw[f"{phase}:{digit}"][1]
            expected.append((x+dx, y, *mask))
            pen += widths[digit]
            last = digit
        if pen != width or expected != actual:
            raise ValueError(f"shaping disagrees for {text}")
    fonts = {f: sha256((assets / f).read_bytes()).hexdigest()
             for f in ("Inter-Regular.ttf", "Inter-Medium.ttf")}
    return dict(revision=REVISION, fonts=fonts, prefix=widths[prefix],
                advances=[widths[d] for d in DIGITS], kerning={p: k for p, k in kern.items() if k},
                runs=runs, digits=[q for q, in digits], masks=masks)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("rune", "deps", "target"):
        cli.add_argument(key, type=lambda s: Path(s).resolve())
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    binary = build(args.rune, args.deps, args.target)
    atlas = capture(binary, args.rune / "crates/rune/assets")
    masks = atlas.pop("masks")
    head = [f'  "{key}": {json.dumps(value)}' for key, value in atlas.items()]
    lines = ["    "+json.dumps(mask) for mask in masks]
    data = "{\n"+",\n".join(head)+',\n  "masks": [\n'+",\n".join(lines)+"\n  ]\n}\n"
    if args.check:
        if ATLAS.read_text() != data:
            raise ValueError("glyph fixture differs")
    else:
        ATLAS.write_text(data)
    print(len(masks), "masks,", len(atlas["kerning"]), "digit pairs adjusted")


if __name__ == "__main__":
    main()
