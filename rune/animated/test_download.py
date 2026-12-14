"""Check the released desktop programs without downloading or executing them."""

import json
import unittest
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

from rune.animated.download import PROGRAMS, verify
from rune.apng.replay_apng import PROGRAMS as PNG_PROGRAMS
from rune.bundle import digest
from rune.webp.cases import PROGRAMS as WEBP_PROGRAMS

DOCS = Path(__file__).resolve().parents[2] / "docs"


class Download(unittest.TestCase):
    name = "animated"
    programs = PROGRAMS

    @classmethod
    def setUpClass(cls):
        cls.archive = DOCS / "downloads" / f"{cls.name}.zip"
        cls.report = json.loads((DOCS / f"{cls.name}-replay.json").read_bytes())
        with ZipFile(cls.archive) as archive:
            cls.files = {i.filename: archive.read(i) for i in archive.infolist()}

    def test_download(self):
        self.assertEqual(
            self.archive.with_suffix(".sha256").read_text(),
            f"{digest(self.archive.read_bytes())}  {self.archive.name}\n",
        )
        verify(self.report, self.files, suite=self.name)
        with ZipFile(self.archive) as archive:
            self.assertEqual(len(archive.infolist()), len(self.files))
            for item in archive.infolist():
                executable = Path(item.filename).name in self.programs
                self.assertEqual(
                    item.external_attr >> 16, 0o100755 if executable else 0o100644
                )

    def test_altered_receipts(self):
        for key, value in [
            ("execution", "qemu"),
            ("target", self.report["results"][1]["target"]),
            ("stats", dict(self.report["results"][0]["stats"], draws=17)),
            ("files", {}),
        ]:
            report = deepcopy(self.report)
            report["results"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify(report, self.files, suite=self.name)

    def test_damaged_programs_and_inputs(self):
        for name, data in self.files.items():
            changed = self.files.copy()
            changed[name] = data[:-1] + bytes([data[-1] ^ 1])
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify(self.report, changed, suite=self.name)


class ApngDownload(Download):
    name = "apng"
    programs = PNG_PROGRAMS

    def test_new_revision_requires_current_decoder(self):
        report = dict(self.report, revision="1" * 40)
        with self.assertRaisesRegex(ValueError, "changed replay"):
            verify(report, self.files, suite=self.name)


class WebpDownload(Download):
    name = "webp"
    programs = WEBP_PROGRAMS


if __name__ == "__main__":
    unittest.main()
