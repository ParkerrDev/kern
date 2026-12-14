"""Check independent page references, complete budget limits and legacy scenes."""

import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from rune.harness import TARGETS
from rune.paint.build import HERE, build, renderer
from rune.paint.kits import packets as legacy
from rune.paint.page_cases import scenes
from rune.paint.page_kits import packets
from rune.paint.page_replay import digest, run
from rune.paint.pages import profile
from rune.paint.replay import check, replay_backdrop, replay_blur, replay_images
from rune.paint.scene import pack


class Pages(unittest.TestCase):
    def test_encoding(self):
        _, frame, _ = next(iter(scenes()))
        first, *rest = frame["primitives"]

        def changed(page):
            draw = dict(first, params=(page, *first["params"][1:]))
            return dict(frame, primitives=[draw, *rest])

        for scene in (
            dict(frame, pages=[]),
            dict(frame, images={}),
            changed(4),
            changed(1.0000000001),
            changed(-1),
            dict(frame, pages=[frame["pages"][0]] * 11),
            dict(frame, pages=[dict(frame["pages"][0], data=bytes(4))]),
        ):
            with self.assertRaises(ValueError):
                pack(scene)
        with self.assertRaises(ValueError):
            pack(dict(frame, pages=[frame["pages"][0]] * 5), compact=True)
        self.assertEqual(profile(True).input_bytes, 5308492)
        self.assertEqual(profile(False).input_bytes, 59768956)

    def check_legacy(self, command, original):
        reference = json.loads((HERE / "frames.json").read_bytes())
        for name, raw in original["inputs"].items():
            data = bytes.fromhex(raw)
            case = reference["cases"][name]
            output = check(command, name, data)
            if "rgba" in case:
                self.assertEqual(output, bytes.fromhex(case["rgba"]), name)
            else:
                self.assertEqual(digest(output), case["rgba_sha256"], name)
            if name in original["clips"]:
                self.assertEqual(check(command, name, b"KRI1" + data[4:]), output, name)
        for bad in original["invalid"]:
            check(command, "invalid legacy scene", bytes.fromhex(bad), 64)
        replay_images(command, original["images"])
        replay_blur(command, original["blur"])
        replay_backdrop(command, original["backdrop"])

    def test_render(self):
        corpus = packets()
        original = json.loads(legacy())
        with TemporaryDirectory() as temp:
            for arch, runner in TARGETS:
                exe = Path(temp) / "paint"
                command = [*runner, exe]
                for compact in (True, False):
                    with self.subTest(arch=arch, compact=compact):
                        text, output = renderer(compact=compact, pages=True)
                        self.assertEqual(output, profile(compact).output_bytes)
                        build(text, arch, exe)
                        stats = run(command, corpus, compact)
                        self.assertEqual(
                            stats,
                            {
                                "frames": 11,
                                "pixels": 133057,
                                "limits": 3,
                                "rejected": 25 if compact else 26,
                            },
                        )
                        print(arch, "compact" if compact else "full", stats, flush=True)
                        if not compact:
                            self.check_legacy(command, original)
                            print(
                                arch,
                                "single-page and earlier streams passed",
                                flush=True,
                            )

    def test_legacy_rejects_page_tags(self):
        entry = next(iter(packets().values()))
        with TemporaryDirectory() as temp:
            exe = Path(temp) / "paint"
            build(renderer()[0], "x86_64", exe)
            for kind in ("cpu", "device"):
                check([exe], kind, bytes.fromhex(entry[kind]), 64)


if __name__ == "__main__":
    unittest.main()
