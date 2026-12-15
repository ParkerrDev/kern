"""Annotation fixtures, controls and command parity without external downloads."""
from io import BytesIO
import unittest
from zipfile import ZipFile

from evaluation.cli import annotation_inputs as source


class Annotations(unittest.TestCase):
    def archive(self, text):
        archive = ZipFile(BytesIO(), "w")
        self.addCleanup(archive.close)
        archive.writestr("common/annotations/ja.xml", f"<ldml><annotations>{text}</annotations></ldml>")
        return archive

    def test_columns(self):
        body = '<annotation cp="日">一日 | 日</annotation><annotation cp="日" type="tts">太陽</annotation>'
        rows = list(source.records(self.archive(body), ["ja"]))
        self.assertEqual(rows, [("ja", "日", "keywords", "一日 | 日"), ("ja", "日", "tts", "太陽")])
        self.assertEqual(source.select(rows, 1, "ja"), ["太陽"])
        self.assertEqual(source.select(rows, 1, "symbols"), ["日"])
        with self.assertRaises(ValueError):
            source.select(rows, 1, "en")

    def test_bad_fields(self):
        for value in ("", "a\nb", "a\tb"):
            archive = self.archive(f'<annotation cp="X">{value}</annotation>')
            with self.assertRaises(ValueError):
                list(source.records(archive, ["ja"]))

    def test_design(self):
        self.assertEqual(len(source.JOBS), 16)
        self.assertEqual(source.JOBS["small"][2], source.JOBS["ja"][2])
        for key, group in source.commands().items():
            self.assertEqual(group["stdin"], "annotations")
            for name in ("SlopLang", "Blood", "ripgrep", "Previous"):
                args = group[name]
                self.assertEqual(args[args.index("-j1"):], group["SlopLang"][2:])
                self.assertEqual(args[-2:], ["-f", "/patterns/" + key])
                self.assertEqual("-v" in args, key == "exclude")
                self.assertEqual("--unicode" in args, name in ("SlopLang", "Previous"))
