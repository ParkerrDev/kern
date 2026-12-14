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
from string import ascii_uppercase, ascii_lowercase, digits
import tempfile

from PIL import Image

from rune.paint.capture import REVISION

HERE = Path(__file__).resolve().parent
ATLAS = HERE / "glyphs.json"
WINDOW = HERE / "window.json"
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


def build(root, deps, target, *, view=None):
    check_source(root)
    assets = root / "crates/rune/assets"
    flags = ["-L", f"dependency={deps}", "-C", "codegen-units=1", "-C", "debuginfo=0",
             "-C", "link-arg=-Wl,--threads=1"]
    for name in ("rune_text", "rune_core", "rune"):
        libs = list(deps.glob(f"lib{name}-*.rlib"))
        if len(libs) != 1:
            raise ValueError(f"expected one compiled {name} under {deps}")
        flags.extend(["--extern", f"{name}={libs[0]}"])
    env = dict(os.environ, RUNE_ASSETS=str(assets), CARGO_TARGET_DIR=str(target),
               CARGO_ENCODED_RUSTFLAGS="\x1f".join(flags))
    cmd = ["cargo", "build", "--offline", "--locked", "-j1"]
    if view is not None:
        env["TODO_VIEW"] = str(view)
        cmd.extend(["--features", "interaction", "--bin", "todo-input"])
    subprocess.run(cmd, env=env, check=True, cwd=HERE / "oracle")
    return target / "debug" / ("todo-input" if view is not None else "todo-glyphs")


def read(binary, names, scale=0):
    result = {}
    for offset in range(0, len(names), 512):
        batch = names[offset:offset + 512]
        env = dict(os.environ, TODO_SCALE=str(scale))
        pipe = io.BytesIO(subprocess.check_output([binary, *batch], timeout=30, env=env))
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


def capture(binary, assets, scale=0):
    variants = [f"{q}:{d}" for d in DIGITS for q in range(4)]
    pairs = ["".join(pair) for pair in product(DIGITS, repeat=2)]
    raw = read(binary, [*CAPTIONS, *DIGITS, *variants, *pairs], scale)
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
    for text, (width, actual) in read(binary, [prefix+n for n in numbers], scale).items():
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


def exposed(value):
    # White text on black in Rune's Linux grayscale pipeline.
    return round(255 * (value / 255)**0.83)


def calibrated(mask, grid, left, top):
    w, h, samples = mask
    data = bytearray.fromhex(samples)
    for offset, value in enumerate(data):
        x = left + offset % w
        y = top + offset // w
        sample = grid.getpixel((x, y))
        if sample != (sample[0],)*3 + (255,):
            raise ValueError("expected opaque grayscale probe")
        if sample[0] == exposed(value):
            continue
        # The outline shader and CPU rasterizer can land on opposite
        # sides of the half-coverage threshold. Accept only this ambiguity.
        if value not in (127, 128) or sample[0] != exposed(255-value):
            raise ValueError(f"unexpected glyph coverage at {x}, {y}")
        data[offset] = 255-value
    return [w, h, data.hex()]


def apply_probe(binary, scale, font):
    # Keep Todo and its output entirely out of this calibration. Each
    # mask must occur as an isolated character in the independent grid.
    env = dict(os.environ, TODO_SCALE=str(scale), RAYON_NUM_THREADS="1", LP_NUM_THREADS="1")
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "WAYLAND_SOCKET"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "letters.png"
        subprocess.run([binary.with_name("todo-probe"), "--scale", str(scale), "--snap", png],
                       timeout=45, check=True, env=env, stdout=subprocess.DEVNULL)
        with Image.open(png) as image:
            if image.size != (384*scale, 744*scale):
                raise ValueError("unexpected probe dimensions")
            grid = image.convert("RGBA")
    alphabet = ascii_uppercase + ascii_lowercase + digits
    names = [f"{style+phase}:{c}" for style in (0, 4) for c in alphabet for phase in range(4)]
    raw = read(binary, names, scale)
    found = {}
    used = set(map(tuple, font["masks"]))
    for i, name in enumerate(names):
        ((dx, dy, w, h, data),) = raw[name][1]
        mask = w, h, data
        if mask not in used:
            continue
        value = calibrated(mask, grid, (4 + 24*(i%16))*scale + dx, (4 + 24*(i//16))*scale + dy)
        if found.setdefault(mask, value) != value:
            raise ValueError("inconsistent mask in probe")
    if found.keys() != used:
        raise ValueError("probe missed required glyphs")
    font["masks"] = [found[tuple(mask)] for mask in font["masks"]]
    return font


def window(primary, single, double):
    # Kern can reuse the scalar samples for the body, Add and all unit-scale
    # digits. Only the two right-aligned labels have a different origin.
    masks = primary["masks"].copy()

    def merge(font, quads):
        result = []
        for x, y, index in quads:
            mask = font["masks"][index]
            if mask not in masks:
                masks.append(mask)
            result.append([x, y, masks.index(mask)])
        return result

    labels = {}
    for title, run in single["runs"].items():
        actual = merge(single, run)
        if actual != primary["runs"][title]:
            labels[title] = actual
    if merge(single, single["digits"]) != primary["digits"]:
        raise ValueError("unit-scale digits changed")
    for scale, font in [(1, single), (2, double)]:
        if (font["prefix"] != scale*primary["prefix"] or
                font["advances"] != [scale*v for v in primary["advances"]] or
                font["kerning"] != {p: scale*k for p, k in primary["kerning"].items()}):
            raise ValueError("nonlinear pen advances")
    runs = {name: merge(double, run) for name, run in double["runs"].items()}
    digits = merge(double, double["digits"])
    return dict(revision=REVISION, labels=labels, double=runs, digits=digits,
                masks=masks[len(primary["masks"]):])


def save(path, atlas, check):
    masks = atlas.pop("masks")
    head = [f'  "{key}": {json.dumps(value)}' for key, value in atlas.items()]
    lines = ["    "+json.dumps(mask) for mask in masks]
    data = "{\n"+",\n".join(head)+',\n  "masks": [\n'+",\n".join(lines)+"\n  ]\n}\n"
    if check:
        if path.read_text() != data:
            raise ValueError("glyph fixture differs")
    else:
        path.write_text(data)
    print(path.name, len(masks), "masks")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("rune", "deps", "target"):
        cli.add_argument(key, type=lambda s: Path(s).resolve())
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    binary = build(args.rune, args.deps, args.target)
    assets = args.rune / "crates/rune/assets"
    atlas = capture(binary, assets)
    single = apply_probe(binary, 1, capture(binary, assets, 1))
    double = apply_probe(binary, 2, capture(binary, assets, 2))
    extra = window(atlas, single, double)
    from . import curves
    curves.capture(binary, args.check)
    save(ATLAS, atlas, args.check)
    save(WINDOW, extra, args.check)


if __name__ == "__main__":
    main()
