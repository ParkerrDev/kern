"""Select Rune mips for image draws and pack a single Paint page."""

import subprocess

from rune.paint.capacity import FULL
from rune.paint.scene import components

from .protocol import MAX_SIDE, levels, pack

PREMUL, NEAREST, LINEAR, BT2020 = 1, 4, 16, 32


def selection(item):
    gain, kind, flags, mode = components(item["params"], 4, "params")
    if kind != 7:
        if "texture" in item:
            raise ValueError("only image draws take a texture")
        return None
    name = item.get("texture")
    if not isinstance(name, str) or not name:
        raise ValueError("expected a named texture on every image draw")
    if any(components(item.get("uv", (0,) * 4), 4, "uv")):
        raise ValueError("a texture replaces the entire UV slot")
    if mode not in range(5) or flags not in range(256):
        raise ValueError("invalid image mode or flags")
    flags = int(flags)
    if flags & (PREMUL | LINEAR | BT2020):
        raise ValueError("expected straight-alpha sRGB or Display P3 bytes")
    field = "rect" if mode < 2 else "border"
    drawn = components(item[field], 4, field)[2:]
    if flags & NEAREST:
        return (name, "nearest", (0, 0)), (gain, kind, flags | PREMUL, mode)
    return (name, "linear", drawn), (gain, kind, flags | PREMUL, mode)


def select(command, texture, mode, drawn, side):
    w, h = texture["width"], texture["height"]
    packet = pack(w, h, texture["data"], mode, drawn, side)
    result = subprocess.run(
        command, input=packet, capture_output=True, check=False, timeout=60
    )
    if result.returncode or result.stderr:
        raise ValueError(
            f"mip selection failed for {w}x{h} image (exit {result.returncode})"
        )
    (mip,) = levels(result.stdout, w, h, mode)
    if max(mip.width, mip.height) > side:
        raise ValueError("selected level exceeds the page")
    return mip


def layout(tiles, side):
    slots = {}
    x = y = height = width = 0
    for key, tile in sorted(
        tiles.items(), key=lambda t: (-t[1].height, -t[1].width, t[0])
    ):
        if x + tile.width > side:
            x, y = 0, height
        if y + tile.height > side:
            raise ValueError("selected levels do not fit in a single image page")
        slots[key] = (x, y, tile.width, tile.height)
        x += tile.width
        width, height = max(width, x), max(height, y + tile.height)
    data = bytearray(4 * width * height)
    for key, (x, y, w, h) in slots.items():
        pixels = tiles[key].pixels
        stride = 4 * w
        for row in range(h):
            start = 4 * ((y + row) * width + x)
            data[start : start + stride] = pixels[row * stride : (row + 1) * stride]
    return slots, {"width": width, "height": height, "data": data}


def prepare(scene, command, side=FULL.atlas):
    if type(side) is not int or not 1 <= side <= FULL.atlas:
        raise ValueError("invalid Paint image page limit")
    if "images" in scene or not isinstance(scene.get("textures"), dict):
        raise ValueError("expected named textures without an image atlas")
    textures = scene["textures"]
    if len(scene["primitives"]) > FULL.records:
        raise ValueError("too many Paint records")
    draws = [selection(item) for item in scene["primitives"]]
    slots = {}
    tiles = {}
    work = area = 0
    for draw in draws:
        if draw is None or draw[0] in slots:
            continue
        key, _ = draw
        name, mode, drawn = key
        if name not in textures:
            raise ValueError(f"missing texture {name}")
        tex = textures[name]
        work += len(tex["data"])
        if work > 4 * MAX_SIDE**2 or len(slots) >= 4096:
            raise ValueError("texture selection work limit exceeded")
        mip = select(command, tex, mode, drawn, side)
        slot = (name, mip.index)
        if slot not in tiles:
            area += mip.width * mip.height
            if area > side**2:
                raise ValueError("selected levels exceed the image page area")
            tiles[slot] = mip
        slots[key] = slot
    if not tiles:
        raise ValueError("no texture draws")
    positions, images = layout(tiles, side)
    primitives = []
    for item, draw in zip(scene["primitives"], draws, strict=True):
        if draw:
            key, params = draw
            item = dict(item, params=params, uv=positions[slots[key]])
            del item["texture"]
        primitives.append(item)
    result = dict(scene, primitives=primitives, images=images)
    del result["textures"]
    return result
