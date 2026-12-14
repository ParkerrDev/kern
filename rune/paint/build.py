"""Compile the Rune paint task for Linux, macOS, Windows or WebAssembly."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from forms import icon, source
from native.stream import build as streams
from rune.paint import pages as image_pages
from rune.paint.capacity import COMPACT, FULL, specialize

# Header, glyph atlas, RGBA dimensions and texels, records and optional matrices.
SCENE_LIMIT = FULL.input_bytes


def renderer(outline=None, *, compact=False, pages=False):
    if pages and outline is not None:
        raise ValueError("fixed outlines do not use image pages")
    if compact and outline is not None:
        raise ValueError("fixed outlines already have exact storage")
    assets = (HERE / "srgb.kn").read_text()
    if outline is None:
        capacity = FULL.frame_bytes
        storage = """  buf packet[128];
  buf atlas[4194304];
  buf images[16777216];
  var image_w;
  var image_h;
  var atlas_w;
  var atlas_h;
  var turn_sin:f32;
  var turn_cos:f32;
  var cpu_clip;
""" + "".join(
            (HERE / (name + ".kn")).read_text()
            for name in (
                "clip_storage",
                "surfaces",
                "blur_storage",
                "backdrop_storage",
                "map_storage",
                "ink_storage",
            )
        )
        files = (
            "scalars",
            "distance",
            "clip",
            "half",
            "trig",
            "transform",
            "footprint",
            "plan",
            "linear",
            "gaussian",
            "blur",
            "composite",
            "shadow",
            "power",
            "boxes",
            "glyph",
            "strokes",
            "bounds",
            "image",
            "backdrop_plan",
            "backdrop_filter",
            "backdrop_color",
            "backdrop",
            "scene",
            "instances",
        )
    else:
        declarations, tail = source.parse(outline)
        shape = declarations.get("outline")
        if (
            tail.strip()
            or len(declarations) != 1
            or not shape
            or shape.kind != "icon"
            or not shape.value.polygon
        ):
            raise ValueError("expected one polygon icon named outline")
        capacity = 4 * shape.value.width * shape.value.height
        assets += "\nicon outline {" + icon.encode(shape.value) + "}\n"
        assets += "solid mesh { extrude outline 1 }\n"
        storage = ""
        files = ("outline",)
    body = [
        (HERE / (name + ".kn")).read_text()
        for name in ("coverage", "alpha", "transfer", "raster", *files)
    ]
    text = "\n".join(
        (assets, "task {", f"  buf frame[{capacity}];", storage, *body, "}", "")
    )
    if compact:
        text, capacity = specialize(text), COMPACT.frame_bytes
    if pages:
        text = image_pages.specialize(text, compact)
    return text, capacity


def blur_probe():
    files = (
        "blur_storage",
        "scalars",
        "alpha",
        "linear",
        "gaussian",
        "blur",
        "blur_probe",
    )
    body = [(HERE / (name + ".kn")).read_text() for name in files]
    return "\n".join(
        ("task { buf packet[16]; buf linear[16777216]; var pixel_work;", *body, "}", "")
    )


def unit(outline=None):
    return renderer(outline)[0]


def build(
    text, arch, dest, *, input_limit=SCENE_LIMIT, output_limit=streams.OUTPUT_LIMIT
):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "renderer.kn"
        path.write_text(text)
        if arch == "wasm32":
            subprocess.run(
                [ROOT / "kern", "build", path, "--target", arch, "--io", "--stream", "-o", dest],
                check=True,
                timeout=30,
            )
            return
        if arch in streams.TARGETS:
            streams.build(
                path, dest, arch, input_limit=input_limit, output_limit=output_limit
            )
            return
        subprocess.run(
            [ROOT / "kern-cross", "build", path, "--target", arch, "--io", "-o", dest],
            check=True,
            timeout=30,
        )
        subprocess.run(
            [ROOT / "kern-cross", "audit", dest],
            check=True,
            timeout=5,
            capture_output=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    source_kind = cli.add_mutually_exclusive_group()
    source_kind.add_argument(
        "--compact",
        action="store_true",
        help="limit each canvas side to 1024, each atlas side to 512 and records to 4096",
    )
    source_kind.add_argument(
        "--blur-probe",
        action="store_true",
        help="filter raw linear RGBA for shader comparison",
    )
    source_kind.add_argument(
        "--outline", type=Path, help="Kern source declaring one icon named outline"
    )
    cli.add_argument(
        "--target", choices=("x86_64", "aarch64", "wasm32", *streams.TARGETS), default="x86_64"
    )
    cli.add_argument("--pages", action="store_true", help="accept multi-page image scenes")
    cli.add_argument("-o", type=Path, required=True)
    args = cli.parse_args()
    try:
        limit = streams.INPUT_LIMIT
        if args.pages and args.blur_probe:
            cli.error("--pages requires a scene renderer")
        if args.blur_probe:
            text, capacity = blur_probe(), 1 << 24
            limit = capacity + 16
        else:
            if not args.outline:
                limit = COMPACT.input_bytes if args.compact else SCENE_LIMIT
            text, capacity = renderer(
                args.outline.read_text() if args.outline else None,
                compact=args.compact,
                pages=args.pages,
            )
            if args.pages:
                limit = image_pages.profile(args.compact).input_bytes
    except ValueError as exc:
        cli.error(str(exc))
    build(text, args.target, args.o, input_limit=limit, output_limit=capacity)
