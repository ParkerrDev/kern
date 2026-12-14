"""Check the mip wire format, Rune's captured bytes and both storage limits."""

import json
import struct
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import TARGETS
from rune.mips.build import COMPACT, FULL, compile_mips
from rune.mips.capture import REFERENCE, REVISION, cases, number, selections
from rune.mips.protocol import levels, pack
from rune.mips.replay import compare, invoke


class Protocol(unittest.TestCase):
    def test_wire_layout(self):
        rgba = bytes.fromhex("000000ff ffffffff")
        request = bytes.fromhex(
            "4b4d5031 02000000 01000000 02000000 0000803f 00000040 ffffffff"
        )
        self.assertEqual(pack(2, 1, rgba, "nearest", (1, 2), 2**32 - 1), request + rgba)
        result = bytes.fromhex("4b4d4f31 01000000 01000000 01000000 01000000 bcbcbcff")
        self.assertEqual(
            levels(result, 2, 1, "linear"), [(1, 1, 1, b"\xbc\xbc\xbc\xff")]
        )

    def test_bad_requests(self):
        pixel = bytes(4)
        for index, args in enumerate(
            (
                (True, 1, pixel),
                (1, 0, b""),
                (FULL + 1, 1, pixel * (FULL + 1)),
                (1, 1, pixel[:-1]),
                (1, 1, pixel + b"x"),
                (1, 1, pixel, "other"),
                (1, 1, pixel, "all", (0, 1)),
                (1, 1, pixel, "all", (0, 0), 1),
                (1, 1, pixel, "linear", (1,)),
                (1, 1, pixel, "nearest", (0, 0), -1),
                (1, 1, pixel, "linear", (0, 0), 2**32),
            )
        ):
            with self.subTest(index=index), self.assertRaises(ValueError):
                pack(*args)

    def test_bad_results(self):
        def result(first, count, w, h, pixels):
            return struct.pack("<4s4I", b"KMO1", first, count, w, h) + bytes(4 * pixels)

        chain = result(0, 2, 2, 1, 3)
        for packet, mode in (
            (chain[:19], "all"),
            (chain[:-1], "all"),
            (chain + b"x", "all"),
            (b"KMO2" + chain[4:], "all"),
            (chain, "other"),
            (chain, "nearest"),
            (result(0, 1, 2, 1, 2), "all"),
            (result(1, 2, 1, 1, 2), "all"),
            (result(0, 0, 2, 1, 0), "linear"),
            (result(2, 1, 1, 1, 1), "linear"),
            (result(0, 1, 1, 2, 2), "nearest"),
            (result(1, 1, 2, 1, 2), "linear"),
        ):
            with self.subTest(packet=packet, mode=mode), self.assertRaises(ValueError):
                levels(packet, 2, 1, mode)


def max_extent(command, w, h):
    # Every pair averages to half intensity in linear light, sRGB code 188.
    rgba = bytes.fromhex("000000ff ffffffff") * (w * h // 2)
    output = invoke(command, f"{w}x{h}", pack(w, h, rgba))
    chain = levels(output, w, h, "all")
    if chain[0].pixels != rgba:
        raise AssertionError((w, h, "changed mip zero"))
    if min(w, h) == 1:
        query = pack(w, h, rgba, "nearest", (1, 1), 2**32 - 1)
        selected = invoke(command, f"nearest {w}x{h}", query)
        if levels(selected, w, h, "nearest") != [chain[0]]:
            raise AssertionError((w, h, "unsigned device limit shrank mip zero"))
    for mip in chain[1:]:
        w, h = max(1, w // 2), max(1, h // 2)
        if mip.pixels != bytes.fromhex("bcbcbcff") * (w * h):
            raise AssertionError((w, h, mip.index, "wrong linear-light average"))


class Kernels(unittest.TestCase):
    def test_profiles(self):
        reference = json.loads(REFERENCE.read_bytes())
        self.assertEqual(reference["revision"], REVISION)
        sources = list(cases())
        for name, w, h, _ in sources:
            choices = reference["cases"][name]["selections"]
            self.assertEqual(
                [(s["filter"], s["drawn"], s["limit"]) for s in choices],
                [
                    (mode, [number(x), number(y)], lim)
                    for mode, x, y, lim in selections(w, h)
                ],
                name,
            )
        with TemporaryDirectory() as tmp:
            for arch, runner in TARGETS:
                for side in (COMPACT, FULL):
                    with self.subTest(arch=arch, side=side):
                        exe = Path(tmp) / f"mips-{arch}-{side}"
                        compile_mips(exe, arch, side)
                        command = [*runner, exe]
                        stats = compare(command, reference, sources, side)
                        max_extent(command, side, 1)
                        max_extent(command, 1, side)
                        if side == COMPACT:
                            max_extent(command, side, side)
                        print(arch, side, stats, flush=True)


if __name__ == "__main__":
    unittest.main()
