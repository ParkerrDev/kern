"""Controls for the paired word scan comparison."""
import json
import unittest

from . import word_blocks as study


class WordBlocks(unittest.TestCase):
    def test_replay(self):
        _, table = study.replay()
        self.assertEqual(table, study.TABLE.read_text())
        self.assertEqual(len(table.splitlines()), 181)

    def test_rejections(self):
        def missing(run):
            run["blocks"].pop()
        def wrong_order(run):
            run["blocks"][1] = dict(reversed(run["blocks"][1].items()))
        def invalid(run):
            run["blocks"][0]["late"]["Pair"][0] = 0
        def selected(run):
            run["blocks"][5]["first"].pop("Blood")
        def changed(run):
            run["commands"]["first"]["Pair"][-1] = "3"
        for edit in (missing, wrong_order, invalid, selected, changed):
            with self.subTest(edit=edit.__name__):
                run = json.loads(study.ARCHIVE.read_bytes())["runs"][0]
                edit(run)
                with self.assertRaises(ValueError):
                    list(study.analyze(run, run["seed"]))
