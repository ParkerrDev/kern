"""Compare a local variant of Rune's sampling arithmetic on the same GPU inputs."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from rune.paint.compare_images import SHADERS, check, classic, run


def variant(rune):
    clip, paint = classic(rune)
    # Keep the modulo dividend nonnegative, even for the minimum signed index.
    for n in ("n", "p"):
        old = f"""var m = k % {n};
        if (m < 0) {{
            m = m + {n};
        }}"""
        new = f"""let t = select(k, -1 - k, k < 0);
        let r = t % {n};
        let m = select(r, {n} - 1 - r, k < 0);"""
        if clip.count(old) != 1:
            raise ValueError("changed wrap_texel")
        clip = clip.replace(old, new)
    # A rounded reciprocal may put an exact seam just below an integer.
    # Confirm the candidate boundary in the numerator's coordinate space.
    old = "let b = vec2<i32>(floor(uv_pos));"
    new = """var cell = floor(uv_pos);
                    if (wrap >= 3u) {
                        let edge = round(uv_pos);
                        let local = (screen - i.border.xy) * i.uv.zw;
                        cell = select(cell, edge, edge * i.border.zw == local);
                    }
                    let b = vec2<i32>(cell);"""
    if paint.count(old) != 1:
        raise ValueError("changed nearest sample")
    return clip, paint.replace(old, new)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", type=Path)
    parser.add_argument("--rune", type=Path, default=Path(".research/rune"))
    args = parser.parse_args()
    sources = variant(args.rune)
    result = run(args.rune, args.renderer.resolve(strict=True), True, sources=sources)
    result["original_shaders"] = SHADERS
    result["shaders"] = {
        name: sha256(code.encode()).hexdigest()
        for name, code in zip(SHADERS, sources, strict=True)
    }
    print(json.dumps(result, indent=2))
    if not check(result, None):
        raise SystemExit(1)
