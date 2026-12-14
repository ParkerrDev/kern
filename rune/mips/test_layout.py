"""Check named texture page placement, serialization and rendering."""

import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import ROOT, TARGETS
from rune.mips.build import COMPACT, compile_mips
from rune.mips.layout import pack_tiles
from rune.mips.protocol import Level
from rune.mips.scene import prepare
from rune.mips.test_scene import draw, scene
from rune.paint.build import build, renderer
from rune.paint.pages import profile
from rune.paint.scenes import _paint, _scene
from rune.paint.test_coverage import execute


def tile(w, h, color):
    data = bytes(
        v for y in range(h) for x in range(w) for v in (color, x % 256, y % 256, 255)
    )
    return Level(0, w, h, memoryview(data))


def crop(page, uv):
    x, y, w, h = uv
    stride = page["width"]
    return b"".join(
        page["data"][4 * (r * stride + x) : 4 * (r * stride + x + w)]
        for r in range(y, y + h)
    )


class Layout(unittest.TestCase):
    def test_reuse_gaps(self):
        sizes = [(6, 5), (5, 4), (2, 4), (5, 3), (8, 2), (3, 2)]
        tiles = {i: tile(w, h, i) for i, (w, h) in enumerate(sizes)}
        slots, pages = pack_tiles(tiles, 8, profile(True))
        self.assertEqual([(p["width"], p["height"]) for p in pages], [(8, 8), (8, 6)])
        self.assertEqual(slots[2], (0, (6, 0, 2, 4)))
        self.assertEqual(slots[5], (0, (5, 5, 3, 2)))
        self.assertEqual(set(tiles), set(slots))
        for key, (index, uv) in slots.items():
            self.assertEqual(crop(pages[index], uv), tiles[key].pixels)
        self.assertEqual(
            pack_tiles(dict(reversed(tiles.items())), 8, profile(True)), (slots, pages)
        )

    def test_full_width_shelf_and_oversized_levels(self):
        sizes = [(1024, 1), (1, 1024), (1025, 1), (1, 1025), (1, 1)]
        tiles = {i: tile(w, h, i) for i, (w, h) in enumerate(sizes)}
        slots, pages = pack_tiles(tiles, 2048, profile(False))
        self.assertEqual(len(pages), 4)
        for key in (2, 3):
            index, uv = slots[key]
            self.assertEqual(uv, (0, 0, *sizes[key]))
            self.assertEqual(pages[index]["data"], tiles[key].pixels)
        self.assertEqual(slots[1][0], slots[4][0])
        self.assertNotEqual(slots[0][0], slots[1][0])

    def test_capacity(self):
        for side, count in [(8, 4), (2048, 10)]:
            sample = tile(side, 8 if side == 8 else 1, 42)
            limits = profile(side == 8)
            tiles = dict.fromkeys(range(count), sample)
            self.assertEqual(len(pack_tiles(tiles, side, limits)[1]), count)
            with self.assertRaisesRegex(ValueError, "count"):
                pack_tiles({**tiles, count: sample}, side, limits)
        with self.assertRaisesRegex(ValueError, "length"):
            pack_tiles({"bad": tile(1, 1, 0)._replace(width=2)}, 2, profile(True))

    def test_padded_bytes(self):
        # These three dedicated images leave 2,048 pixels in the full profile.
        # Both small tiles fit that area, but the 65 by 64 cropped page does not.
        data = memoryview(bytes(4 * 2048**2))
        sizes = [(2048, 2048), (2048, 2048), (2048, 1023), (1, 64), (64, 1)]
        tiles = {i: Level(0, w, h, data[: 4 * w * h]) for i, (w, h) in enumerate(sizes)}
        limits = profile(False)
        self.assertLess(sum(len(t.pixels) for t in tiles.values()), limits.budget)
        with self.assertRaisesRegex(ValueError, "padded"):
            pack_tiles(tiles, 2048, limits)

    def test_cli_spill(self):
        # Neither axis can share the other image's 512-pixel shelf page.
        red, white = bytes.fromhex("ff0000ff"), bytes.fromhex("ffffffff")
        green, blue = bytes.fromhex("00ff00ff"), bytes.fromhex("0000ffff")
        frame = _scene(
            draw("v", flags=4),
            draw("h", 2, flags=4),
            draw("v", 4, flags=4),
            size=(6, 2),
        )
        frame["textures"] = {
            "v": {"width": 1, "height": 512, "data": list(red * 256 + white * 256)},
            "h": {"width": 512, "height": 1, "data": list(green * 256 + blue * 256)},
        }
        expected = b"".join(c * 2 + green + blue + c * 2 for c in (red, white))
        with TemporaryDirectory() as temp:
            exe, paint, path = (
                Path(temp) / name for name in ("mips", "paint", "scene.json")
            )
            compile_mips(exe, side=COMPACT)
            path.write_text(json.dumps(frame))
            args = [
                sys.executable,
                "-B",
                "-m",
                "rune.paint.scene",
                path,
                "--compact",
                "--mips",
                exe,
            ]
            packets = {}
            for native, magic in ((False, b"KRS6"), (True, b"KRI5")):
                cmd = [*args, "--pages"]
                if native:
                    cmd.append("--native-clip")
                packet = subprocess.check_output(cmd, cwd=ROOT, timeout=15)
                self.assertEqual(packet[:4], magic)
                packets[magic] = packet
            for arch, runner in TARGETS:
                build(renderer(compact=True, pages=True)[0], arch, paint)
                for magic, packet in packets.items():
                    execute([*runner, paint], packet, expected, (arch, magic))

    def test_named_textures(self):
        frame = scene()
        frame["primitives"].extend([_paint(0), draw("bw", w=1.5), draw("bw", flags=4)])
        original = deepcopy(frame)
        with TemporaryDirectory() as temp:
            exe = Path(temp) / "mips"
            compile_mips(exe, side=COMPACT)
            result = prepare(frame, [exe], 8, pages=True)
            for pages in (False, True):
                with self.assertRaisesRegex(ValueError, "atlas"):
                    prepare(dict(frame, pages=[]), [exe], 8, pages=pages)
            with self.assertRaises(ValueError):
                prepare(frame, [exe], 8)
        self.assertEqual(frame, original)
        self.assertNotIn("images", result)
        self.assertNotIn("textures", result)
        self.assertEqual(len(result["pages"]), 2)
        items = result["primitives"]
        self.assertEqual(len(items), len(frame["primitives"]))
        self.assertEqual(items[4], frame["primitives"][4])
        for item, source in zip(items, frame["primitives"], strict=True):
            self.assertEqual(item["rect"], source["rect"])
            self.assertNotIn("texture", item)
        for before, after in ((0, 5), (2, 6)):
            self.assertEqual(items[before]["uv"], items[after]["uv"])
            self.assertEqual(items[before]["params"], items[after]["params"])
        for item, pixel in zip(
            items[:4],
            ("bcbcbcff", "0000bc80", "000000ff ffffffff", "bcbcbcff"),
            strict=True,
        ):
            page, kind, flags, _ = item["params"]
            self.assertIs(type(page), int)
            self.assertEqual(kind, 7)
            self.assertTrue(flags & 1)
            rgba = bytes.fromhex(pixel)
            w, h = item["uv"][2:]
            self.assertEqual(
                crop(result["pages"][page], item["uv"]), rgba * (4 * w * h // len(rgba))
            )


if __name__ == "__main__":
    unittest.main()
