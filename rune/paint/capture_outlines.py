"""Capture white silhouettes of the single-polygon icon corpus in Rune."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

from forms import icon, solid
from rune.paint.capture import REVISION, primitive, reference
from rune.paint.capture_coverage import inspect, verify_frame


def outlines():
    root = Path(__file__).resolve().parents[2] / "forms" / "icons"
    for path in sorted(root.glob("*.svg")):
        shape = icon.from_svg(path.read_text())
        if shape.polygon:
            yield path.stem, shape


def primitives(shape):
    mesh = solid.extrude(shape.polygon, 1)
    faces = [f for f in mesh.faces if all(mesh.vertices[i][2] == 1 for i in f)]

    # Derive exterior edges from incidence, independently of Kern's index test.
    def edges(face):
        return [frozenset(pair) for pair in zip(face, face[1:] + face[:1])]

    uses = Counter(edge for face in faces for edge in edges(face))
    for node, face in enumerate(faces, 1):
        layer = primitive(node, [mesh.vertices[i][:2] for i in face])
        layer["rect"] = layer["clip"] = [0, 0, shape.width, shape.height]
        layer["params"][0] = sum(
            1 << i for i, edge in enumerate(edges(face)) if uses[edge] == 1
        )
        yield layer


def capture(binary):
    hashes = {}
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "scene.json"
        for name, shape in outlines():
            scene = {
                "width": shape.width,
                "height": shape.height,
                "clear": [0] * 4,
                "primitives": list(primitives(shape)),
                "atlas": {"width": 1, "height": 1, "data": [0]},
            }
            file.write_text(json.dumps(scene))
            rgba = bytearray()
            for y in range(shape.height):
                for x in range(shape.width):
                    rgba.extend(inspect(binary, file, x, y)["resolved_rgba"])
            verify_frame(binary, file, rgba)
            hashes[name] = hashlib.sha256(rgba).hexdigest()
    return {"revision": REVISION, "sha256": hashes}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    args = cli.parse_args()
    print(
        json.dumps(capture(reference(args.source, args.target_dir.resolve())), indent=2)
    )
