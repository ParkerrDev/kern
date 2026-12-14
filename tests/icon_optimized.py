"""Check corpus coverage and reject SVG shortcuts that change the image."""
import csv
import shutil
import unittest
from hashlib import sha256

from bench.icon_optimized import CORPUS, REPORT, TOOLS, representations, verify


def read_report(file):
    with file.open(newline="") as stream:
        rows = [row for row in csv.DictReader(stream) if row["kind"] == "icon"]
    indexed = {(row["case"], row["format"]): row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError("duplicate icon measurement")
    return indexed


class IconMeasurements(unittest.TestCase):
    def test_same_inputs_as_pilot(self):
        pilot = read_report(REPORT.with_name("form-tokens.csv"))
        measured = read_report(REPORT)
        expected = {(p.stem, label) for p in CORPUS.glob("*.svg")
                    for label in ("SVG", "SVGO", "Kern", "Kern named")}
        self.assertEqual(set(measured), expected)
        self.assertEqual({key: row for key, row in measured.items() if key[1] != "SVGO"}, pilot)

    def test_requires_standalone_canvas(self):
        original = (CORPUS / "play.svg").read_text()
        with self.assertRaisesRegex(ValueError, "canvas"):
            verify("play", original, original, original.replace(' viewBox="0 0 24 24"', ""))

    @unittest.skipUnless(shutil.which("rsvg-convert"), "librsvg unavailable")
    def test_changed_pixels(self):
        original = (CORPUS / "eye.svg").read_text()
        changed = original.replace('stroke="#000"', 'stroke="#f00"')
        with self.assertRaisesRegex(ValueError, "SVGO changed the raster"):
            verify("eye", original, original, changed)
        with self.assertRaisesRegex(ValueError, "Kern export changed the raster"):
            verify("eye", original, changed, original)

    @unittest.skipUnless(shutil.which("rsvg-convert") and (TOOLS / "node_modules/.bin/svgo").is_file(),
                         "install librsvg and the pinned optimizer to check the rasters")
    def test_rebuild_sources(self):
        measured = read_report(REPORT)
        for name, versions in representations():
            for label, text in versions.items():
                with self.subTest(name=name, label=label):
                    row = measured.pop((name, label))
                    self.assertEqual(row["sha256"], sha256(text.encode()).hexdigest())
                    self.assertEqual(int(row["bytes"]), len(text.encode()))
        self.assertFalse(measured)


if __name__ == "__main__":
    unittest.main()
