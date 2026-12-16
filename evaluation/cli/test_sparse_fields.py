"""Rebuild each table and check that the controls carried over byte for byte."""
import json
import unittest
from dataclasses import replace

from . import sparse_fields as fields
from .listing import intervals


class SparseFields(unittest.TestCase):
    def test_replay(self):
        initial = json.loads(fields.study.archive.read_bytes())
        for study in (fields.study, fields.full, replace(fields.full, archive=fields.REPEAT)):
            with self.subTest(archive=study.archive):
                data = json.loads(study.archive.read_bytes())
                for key in ("inputs", "fixture", "flags", "rounds", "warmup", "seed"):
                    self.assertEqual(data[key], initial[key])
                for name in ("bawk", "measure", "previous"):
                    self.assertEqual(data["binaries"][name], initial["binaries"][name])
                if study is not fields.study:
                    self.assertEqual(data["binaries"]["scan"], initial["binaries"]["lfields"])
                    self.assertEqual(data["sources"]["previous_image"], initial["compiler_image"])
                    self.assertEqual(data["sources"]["scan"], initial["sources"]["lfields"])
                    self.assertEqual(data["sources"]["lfields"], initial["sources"]["lfields"])
                _, table = study.report(data)
                self.assertEqual(len(table.splitlines()), 1 + 36*(len(study.names)-1))
                self.assertEqual(table, study.archive.with_suffix(".csv").read_text())
                self.assertEqual(data["intervals"], intervals(data, tuple(study.jobs), study.names))
        final = json.loads(fields.full.archive.read_bytes())
        self.assertTrue(set(final["cpus"]).isdisjoint(data["cpus"]))
        self.assertNotEqual(final["samples"], data["samples"])

    def test_rejections(self):
        for study in (fields.study, fields.full):
            for key in study.pins:
                with self.subTest(key=key, archive=study.archive):
                    data = json.loads(study.archive.read_bytes())
                    data[key] = {}
                    with self.assertRaises(ValueError):
                        study.checked(data)
            data = json.loads(study.archive.read_bytes())
            del data["samples"][2]["forward"]["Blood"]
            with self.assertRaises(ValueError):
                study.checked(data)
