"""Capture opaque hard-edge coverage from the pinned Rune CPU renderer."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"
PANEL = [(0, 0), (8, 0), (8, 3), (5, 3), (5, 6), (0, 6)]
FACES = [(5, 0, 1), (1, 2, 3), (5, 1, 3), (3, 4, 5)]
CASES = {
    "panel": [[PANEL[i] for i in face] for face in FACES],
    "square": [[(1, 1), (7, 1), (7, 7)], [(7, 7), (1, 7), (1, 1)]],
    "reverse": [[(7, 7), (7, 1), (1, 1)], [(1, 1), (1, 7), (7, 7)]],
    "slope": [[(1, 6), (4, 1), (7, 6)], [(1, 6), (4, 1), (1, 1)]],
    "degenerate": [[(0, 0), (2, 2), (7, 7)], [(1, 1), (1, 1), (2, 3)]],
}
WIDTH, HEIGHT = 9, 8


def primitive(node, triangle):
    a, b, c = triangle
    return {
        "node": node,
        "source": "mask",
        "rect": [0, 0, WIDTH, HEIGHT],
        "radii": [*a, *b],
        "uv": [*c, 0, 0],
        "params": [0, 6, 0, 0],
        "fill": [1, 1, 1, 1],
        "border": [0] * 4,
        "fade": [0] * 4,
        "clip": [0, 0, WIDTH, HEIGHT],
    }


def render(binary, path, triangles):
    scene = {
        "width": WIDTH,
        "height": HEIGHT,
        "clear": [0] * 4,
        "primitives": [primitive(i, t) for i, t in enumerate(triangles, 1)],
        "atlas": {"width": 1, "height": 1, "data": [0]},
    }
    path.write_text(json.dumps(scene))
    owners = {"clear": "."}
    owners.update(
        {f"node={i} source=mask kind=6": str(i) for i in range(1, len(triangles) + 1)}
    )
    rows = []
    for y in range(HEIGHT):
        row = ""
        for x in range(WIDTH):
            reply = subprocess.check_output(
                [binary, "--scene", path, "--blame", f"{x},{y}"], text=True, timeout=10
            )
            _, owner = reply.splitlines()
            row += owners[owner]
        rows.append(row)
    return rows


def capture(binary):
    result = {"revision": REVISION, "width": WIDTH, "height": HEIGHT, "cases": {}}
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "scene.json"
        for name, triangles in CASES.items():
            layers = [render(binary, file, [t]) for t in triangles]
            result["cases"][name] = {
                "triangles": triangles,
                "layers": layers,
                "owners": render(binary, file, triangles),
            }
    return json.dumps(result, indent=2) + "\n"


def reference(source, target):
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=source, text=True, timeout=10
    ).strip()
    if revision != REVISION:
        raise ValueError(f"expected Rune at {REVISION}")
    subprocess.run(
        ["git", "diff", "--quiet", "HEAD"], cwd=source, check=True, timeout=30
    )
    subprocess.run(
        [
            "cargo",
            "+1.99.1",
            "build",
            "--locked",
            "-j1",
            "--target-dir",
            target,
            "-p",
            "rune-ref",
        ],
        cwd=source,
        check=True,
        timeout=900,
    )
    return target / "debug" / "rune-ref"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target-dir", type=Path, default=Path("build/rune-ref"))
    args = cli.parse_args()
    print(capture(reference(args.source, args.target_dir.resolve())), end="")
