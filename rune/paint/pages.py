"""Specialize the Paint stream for bounded, independently addressed RGBA pages."""

import struct
from dataclasses import dataclass
from pathlib import Path

from .capacity import COMPACT, FULL

CPU = b"KRS6"
DEVICE = b"KRI5"


@dataclass(frozen=True)
class Profile:
    count: int
    side: int
    budget: int
    input_bytes: int
    output_bytes: int


def profile(compact):
    limits = COMPACT if compact else FULL
    count = 4 if compact else 10
    budget = (4 if compact else 40) << 20
    common = limits.input_bytes - 8 - 4 * limits.atlas**2
    return Profile(
        count, limits.atlas, budget, common + 4 + 8 * count + budget, limits.frame_bytes
    )


def encode(pages, limits):
    if not isinstance(pages, (list, tuple)) or not 1 <= len(pages) <= limits.count:
        raise ValueError(f"expected 1 to {limits.count} image pages")
    data = bytearray(struct.pack("<I", len(pages)))
    available = limits.budget
    for page in pages:
        w, h = page["width"], page["height"]
        if any(type(n) is not int or not 1 <= n <= limits.side for n in (w, h)):
            raise ValueError("invalid image page dimensions")
        size = w * h * 4
        if size > available or len(page["data"]) != size:
            raise ValueError("invalid length or total image page budget exceeded")
        data.extend(struct.pack("<II", w, h))
        rgba = bytes(page["data"])
        if len(rgba) != size:
            raise ValueError("expected byte-sized page components")
        data.extend(rgba)
        available -= size
    return bytes(data)


def specialize(text, compact):
    limits = profile(compact)
    storage = f"""buf images[{limits.budget}];
  var paged;
  var page_count;
  var page_base;
  words page_width[{limits.count}];
  words page_height[{limits.count}];
  words page_start[{limits.count}];"""
    code = Path(__file__).with_suffix(".kn").read_text()
    reader = Path(__file__).with_name("page_reader.kn").read_text()
    # Preserve the single-page source and its allocation for existing builds.
    changes = (
        (f"buf images[{4 * limits.side**2}];", storage),
        (
            "  proc valid_image() {",
            code + "\n  proc valid_image() {\n    if select_page() != 0 { return 0; }",
        ),
        (
            "let origin = i64(field(21)) * image_w",
            "let origin = page_base + i64(field(21)) * image_w",
        ),
        (
            "  proc main() {",
            f"  proc page_side() {{ return {limits.side}; }}\n"
            + reader
            + "\n  proc main() {",
        ),
        (
            "    return render(kind);",
            """    if kind == 7 && select_page() != 0 { return 1; }
    return render(kind);""",
        ),
        ("var width = load32(packet, 0);", "var width = scene_tag(load32(packet, 0));"),
        ("if rgba && read_images() != 0", "if rgba && read_pages() != 0"),
    )
    for old, new in changes:
        if text.count(old) != 1:
            raise ValueError(f"expected one page binding for {old}")
        text = text.replace(old, new)
    return text
