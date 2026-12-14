"""Select Rune mips for image draws and pack Paint image pages."""

import subprocess

from rune.paint.capacity import COMPACT, FULL
from rune.paint.pages import profile
from rune.paint.scene import components

from .chain import Chain
from .layout import pack_tiles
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


def prepare(scene, command, side=FULL.atlas, *, pages=False):
    if type(side) is not int or not 1 <= side <= FULL.atlas:
        raise ValueError("invalid Paint image page limit")
    if (
        "images" in scene
        or "pages" in scene
        or not isinstance(scene.get("textures"), dict)
    ):
        raise ValueError("expected named textures without an image atlas")
    compact = pages and side <= COMPACT.atlas
    limits = profile(compact) if pages else None
    budget = min(limits.budget, limits.count * 4 * side**2) if limits else 4 * side**2
    textures = scene["textures"]
    if len(scene["primitives"]) > (COMPACT if compact else FULL).records:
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
        if not isinstance(tex, Chain):
            work += len(tex["data"])
        if work > 4 * MAX_SIDE**2 or len(slots) >= 4096:
            raise ValueError("texture selection work limit exceeded")
        if isinstance(tex, Chain):
            mip = tex.select(mode, drawn, side)
        else:
            mip = select(command, tex, mode, drawn, side)
        slot = (name, mip.index)
        if slot not in tiles:
            area += mip.width * mip.height
            if 4 * area > budget:
                raise ValueError("selected levels exceed the image page area")
            tiles[slot] = mip
        slots[key] = slot
    if not tiles:
        raise ValueError("no texture draws")
    positions, images = pack_tiles(tiles, side, limits)
    primitives = []
    for item, draw in zip(scene["primitives"], draws, strict=True):
        if draw:
            key, params = draw
            index, uv = positions[slots[key]]
            if pages:
                params = (index, *params[1:])
            item = dict(item, params=params, uv=uv)
            del item["texture"]
        primitives.append(item)
    result = dict(scene, primitives=primitives)
    if pages:
        result["pages"] = images
    else:
        (result["images"],) = images
    del result["textures"]
    return result
