"""Verify the published programs, copy schedules and both timing boundaries."""
from collections import Counter
import json
import lzma
import unittest

from evaluation.micro import copy_pages as pages, copy_tiles as tiles, two_fields, word_summary


class CopyTiles(unittest.TestCase):
    def test_process_tables(self):
        studies = tiles.load()
        page = (tiles.ROOT.parent.parent/"copy_tiles.md").read_text()
        for table in tiles.tables(studies):
            self.assertIn(table,page)
        self.assertEqual(sum(len(s["measurements"]) for s in studies.values()),400*4)
        for report in studies.values():
            for row in report["marker_shares"]:
                self.assertTrue(all(0<v<=1 for v in row.values()))
        self.assertEqual(len(studies["fields"]["marker_shares"][0]),16*5)

    def test_copy_schedule(self):
        for seed in pages.SEEDS:
            counts = Counter()
            for case,order in pages.schedule(seed):
                self.assertEqual(sorted(order),[0,1,2])
                if case[0]>=two_fields.WARM:
                    counts[case[1:],order] += 1
            self.assertEqual(len(counts),96*6)
            self.assertEqual(set(counts.values()),{two_fields.BLOCKS//6})

    def test_reject_missing_or_changed_copy(self):
        seed = pages.SEEDS[0]
        case,order = next(pages.schedule(seed))
        prefix = " ".join(map(str,case))+" "
        for data in ("",prefix+"3 1",prefix+str(order[0])+" 0",prefix+str(order[0])+" 1"):
            with self.assertRaisesRegex(ValueError,"invalid copy observation"):
                pages.analyze(seed,data)

    def test_copy_results(self):
        runs = json.loads(lzma.decompress(pages.DEST.read_bytes()))
        meta = word_summary.read(tiles.ROOT,"windows")["inputs"]
        pages.validate(runs,meta)
        page = (tiles.ROOT.parent.parent/"copy_tiles.md").read_text()
        self.assertIn(pages.tables(runs),page)
        for run in runs:
            self.assertEqual(len(run["raw"].splitlines()),96*3*(two_fields.WARM+two_fields.BLOCKS))
            self.assertEqual(set(run["estimates"]),set(pages.STATES))
            for state in run["estimates"].values():
                self.assertEqual(len(state),24*2)
        runs[0]["raw"] += "\n"
        with self.assertRaisesRegex(ValueError,"changed copy samples"):
            pages.validate(runs,meta)
