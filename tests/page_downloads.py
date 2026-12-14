"""Check the exact full and compact page programs delivered to each desktop."""

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from statistics import median
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path[0] = str(ROOT)
from native.stream.build import TARGETS
from rune.paint.measure_pages import workloads
from rune.paint.page_download import filenames, verify
from rune.paint.page_replay import digest, packet, sample

DOCS = ROOT / "docs"
ARCHIVE = DOCS / "downloads" / "paint-pages.zip"


class PaintPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((DOCS / "page-replay.json").read_bytes())
        with ZipFile(ARCHIVE) as archive:
            cls.files = {
                item.filename: archive.read(item) for item in archive.infolist()
            }
            cls.modes = {
                item.filename: item.external_attr >> 16 for item in archive.infolist()
            }
            if len(archive.namelist()) != len(cls.files):
                raise ValueError("duplicate download entries")

    def test_archive(self):
        self.assertEqual(
            ARCHIVE.with_suffix(".sha256").read_text(),
            f"{digest(ARCHIVE.read_bytes())}  {ARCHIVE.name}\n",
        )
        verify(self.report, self.files)
        for target, (_, system) in TARGETS.items():
            for name in filenames(target).values():
                self.assertEqual(
                    self.modes[f"{target}/{name}"],
                    0o100644 if system == "windows" else 0o100755,
                )

    def test_unsupported_claims(self):
        for key, value in (
            ("execution", "qemu"),
            ("machine", "other"),
            ("revision", "0" * 40),
            ("results", {}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                changed = deepcopy(self.report)
                changed["results"][0][key] = value
                verify(changed, self.files)
        changed = deepcopy(self.report)
        changed["results"][1]["results"]["paint-small"]["rejected"] -= 1
        with self.assertRaises(ValueError):
            verify(changed, self.files)

    def test_resident_samples(self):
        results = json.loads((DOCS / "page-memory.json").read_bytes())
        self.assertEqual(results["machine"], "x86_64")
        self.assertEqual(set(results["programs"]), set(filenames("x86_64-linux")))
        for name, info in results["programs"].items():
            image = self.files["x86_64-linux/" + name]
            self.assertEqual(
                (digest(image), len(image)), (info["sha256"], info["exe_bytes"])
            )
        for (label, sizes), row in zip(workloads(), results["rows"], strict=True):
            last = len(sizes) - 1
            data = packet(sizes, [sample(*sizes[-1], last)])
            self.assertEqual((label, digest(data)), (row["label"], row["input_sha256"]))
            self.assertEqual(row["pages"], [list(size) for size in sizes])
            self.assertEqual(row["rgba"], bytes([31 + last, 7, 201, 255]).hex())
            expected = (
                {"paint", "paint-direct"}
                if label == "full budget"
                else set(results["programs"])
            )
            self.assertEqual(set(row["rss_kib"]), expected)
            self.assertEqual(set(row["median_kib"]), expected)
            for name, values in row["rss_kib"].items():
                self.assertEqual(len(values), 7)
                self.assertTrue(all(type(x) is int and x > 0 for x in values))
                self.assertEqual(median(values), row["median_kib"][name])
        html = (DOCS / "index.html").read_text()
        for n in results["rows"][-1]["median_kib"].values():
            self.assertIn(f"{n:,} KiB", html)
        self.assertIn(self.report["url"], html)

    def test_wrong_program(self):
        for src, dst in (
            ("x86_64-linux/paint", "x86_64-linux/paint-small"),
            ("aarch64-windows/paint.exe", "x86_64-windows/paint.exe"),
            ("aarch64-linux/paint", "aarch64-macos/paint"),
        ):
            with self.subTest(src=src, dst=dst), self.assertRaises(ValueError):
                changed = self.files.copy()
                changed[dst] = changed[src]
                verify(self.report, changed)

    def test_changed_inputs(self):
        for name in (
            "pages.json",
            "page_replay.py",
            "paint-small.kn",
            "x86_64-macos/paint",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                changed = self.files.copy()
                data = changed[name]
                changed[name] = data[:-1] + bytes([data[-1] ^ 1])
                verify(self.report, changed)


if __name__ == "__main__":
    unittest.main()
