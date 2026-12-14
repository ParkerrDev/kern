"""Check the public Rune paint archives and native receipts offline."""

import json
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from struct import unpack_from
from zipfile import ZipFile

# Running by filename would otherwise import tests/native.py as native.
ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[0] = str(ROOT)

from evaluation.builds.runner import crc32c
from native.stream.build import CPUS, HEADER, TARGETS
from rune.paint.build import HERE, unit
from rune.paint.capture import REVISION
from rune.paint.downloads import receipts
from rune.paint.kits import packets
from rune.paint.replay import embedded

DOCS = ROOT / "docs"


def digest(data):
    return sha256(data).hexdigest()


class PaintDownloads(unittest.TestCase):
    def check_image(self, image, cpu, system, module_hash):
        if system == "linux":
            self.assertEqual(image[:6], b"\x7fELF\x02\x01")
            self.assertEqual(unpack_from("<H", image, 18)[0], CPUS[cpu])
        elif system == "macos":
            machine = {"x86_64": 0x01000007, "aarch64": 0x0100000C}
            self.assertEqual(unpack_from("<II", image), (0xFEEDFACF, machine[cpu]))
        else:
            machine = {"x86_64": 0x8664, "aarch64": 0xAA64}
            self.assertEqual(image[:2], b"MZ")
            offset = unpack_from("<I", image, 60)[0]
            self.assertEqual(
                unpack_from("<4sH", image, offset), (b"PE\0\0", machine[cpu])
            )
        module = embedded(image, module_hash)
        self.assertEqual(HEADER.unpack_from(module)[1], CPUS[cpu])
        self.assertEqual(module[-8:-4], b"KRN1")
        self.assertEqual(
            unpack_from("<I", module, len(module) - 4)[0], crc32c(module[:-4])
        )
        return module

    def check_archive(self, path, binary, files, hashes, report, row):
        with ZipFile(path) as archive:
            names = [*files, binary, "README.txt"]
            self.assertCountEqual(
                archive.namelist(), [f"{path.stem}/{n}" for n in names]
            )
            for name in names:
                entry = archive.getinfo(f"{path.stem}/{name}")
                mode = 0o100755 if name == binary else 0o100644
                self.assertEqual(entry.external_attr >> 16, mode)
                if name in files:
                    self.assertEqual(archive.read(entry), files[name], name)
            instructions = archive.read(f"{path.stem}/README.txt").decode()
            lines = instructions.splitlines()
            executable = binary if binary.endswith(".exe") else "./" + binary
            for name, expected in hashes.items():
                self.assertIn(f"{executable} < {name}.krs > {name}.rgba", lines)
                self.assertIn(f"{expected}  {name}.rgba", lines)
            for value in (report["revision"], REVISION, report["url"], row["target"]):
                self.assertIn(value, instructions)
            image = archive.read(f"{path.stem}/{binary}")
            self.assertEqual(len(image), row["bytes"])
            self.assertEqual(digest(image), row["image_sha256"])
            return image

    def check_kit(self, row, suffix, files, common):
        self.assertRegex(row["control_sha256"], r"^[0-9a-f]{64}$")
        inputs = {
            "LICENSE": digest(files["LICENSE"]),
            "frames.json": common["fixture_sha256"],
            "packets.json": common["packets_sha256"],
            "paint" + suffix: row["image_sha256"],
            "paint-crc" + suffix: row["control_sha256"],
            "paint.kn": common["source_sha256"],
            "replay.py": digest((HERE / "replay.py").read_bytes()),
        }
        kit = {
            "target": row["target"],
            "revision": REVISION,
            "module_sha256": row["module_sha256"],
            "inputs": dict(sorted(inputs.items())),
        }
        metadata = (json.dumps(kit, indent=2) + "\n").encode()
        self.assertEqual(digest(metadata), row["kit_sha256"])

    def test_native_downloads(self):
        report, rows = receipts(DOCS / "paint-replay.json")
        output = DOCS / "downloads/paint"
        frames = (HERE / "frames.json").read_bytes()
        cases = json.loads(frames)["cases"]
        corpus = packets().encode()
        files = {
            "paint.kn": unit().encode(),
            "LICENSE": (HERE.parent / "LICENSE").read_bytes(),
        }
        hashes = {}
        for scene, case in (("paint.krs", "mark"), ("transforms.krs", "transforms")):
            files[scene] = (DOCS / scene).read_bytes()
            self.assertEqual(digest(files[scene]), cases[case]["input_sha256"])
            hashes[scene.removesuffix(".krs")] = cases[case]["rgba_sha256"]
        batches = json.loads(corpus)
        for name in ("blur", "images", "backdrop"):
            demo, expected = batches[name]["demo"]
            files[name + ".krs"] = (DOCS / (name + ".krs")).read_bytes()
            self.assertEqual(files[name + ".krs"], bytes.fromhex(demo))
            hashes[name] = expected
        common = {
            "backdrop_frames": 17,
            "backdrop_pixels": 3228,
            "backdrop_device_clips": 17,
            "backdrop_rejections": 23,
            "backdrop_demo_sha256": batches["backdrop"]["demo"][1],
            "image_frames": 28,
            "image_pixels": 2494,
            "image_device_clips": 28,
            "image_rejections": 34,
            "image_last_texel": "e902e2d2",
            "image_demo_sha256": batches["images"]["demo"][1],
            "blur_frames": 15,
            "blur_pixels": 5231,
            "blur_device_clips": 15,
            "blur_rejections": 9,
            "blur_demo_sha256": batches["blur"]["demo"][1],
            "revision": REVISION,
            "execution": "native",
            "fixture_sha256": digest(frames),
            "source_sha256": digest(files["paint.kn"]),
            "packets_sha256": digest(corpus),
            "frames": 149,
            "pixels": 580136,
            "device_clips": 138,
            "malformed": 59,
            "crc_rejections": 1,
        }
        modules = {}
        sums = []
        self.assertEqual(len(rows), 6)
        self.assertCountEqual(
            [path.name for path in output.iterdir()],
            ["SHA256SUMS", *(f"paint-{target}.zip" for target in rows)],
        )
        for target, row in sorted(rows.items()):
            with self.subTest(target=target):
                cpu, system = TARGETS[target]
                self.assertTrue(row["system"])
                machine = row["machine"].lower()
                self.assertEqual(
                    {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine), cpu
                )
                for key, expected in common.items():
                    self.assertIs(type(row[key]), type(expected), key)
                    self.assertEqual(row[key], expected, key)
                suffix = ".exe" if system == "windows" else ""
                binary = "paint" + suffix
                path = output / f"paint-{target}.zip"
                sums.append(f"{digest(path.read_bytes())}  {path.name}\n")
                image = self.check_archive(path, binary, files, hashes, report, row)
                module = self.check_image(image, cpu, system, row["module_sha256"])
                self.assertEqual(module, modules.setdefault(cpu, module))
                self.check_kit(row, suffix, files, common)
        self.assertEqual((output / "SHA256SUMS").read_bytes(), "".join(sums).encode())


if __name__ == "__main__":
    unittest.main()
