"""Negative checks for the shuffle study after manifest validation."""
from copy import deepcopy
import unittest

import shuffle_report as report


class ShuffleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builds,cls.trials,_ = report.validate()
        cls.previous = report.old.prior.read(report.p.PREVIOUS/"builds.json")
        cls.sdk = report.footprint.verify()[1]["filters-batch-u8-simd.wasm"]

    def test_published(self):
        report.published()

    def test_listing(self):
        for study,name,key in ((report.b,"Slop","middle"),(report.b,"Slop","intensity"),
                               (report.b,"C","middle"),(report.b,"C segments","clip"),
                               (report.p,"Or pre","ascending"),(report.s,report.SELECTED,"choose")):
            builds = {key:deepcopy(value) for key,value in self.builds.items()}
            builds[study]["modules"][name]["maps"][key]["listing"] = "a"*64
            with self.assertRaises(ValueError):
                report.check_paths(builds,self.previous,self.sdk)

    def test_unchanged_variant(self):
        builds = {key:deepcopy(value) for key,value in self.builds.items()}
        modules = builds[report.b]["modules"]
        modules["C gather"] = modules["C SIMD"]
        with self.assertRaises(ValueError):
            report.check_paths(builds,self.previous,self.sdk)

    def test_passes_and_copies(self):
        for study,_ in report.STUDIES:
            for edit in ("passes","copy","guard","order"):
                data = deepcopy(self.trials[study][1])
                row = data["engines"]["reverse"]["webkit"]["results"]["ascending"]
                if edit=="passes":
                    data["passes"] *= 2
                elif edit=="copy":
                    row["samples"]["C copy"].pop()
                elif edit=="guard":
                    row["checkedBytes"] -= 16
                else:
                    data["orders"]["forward"][0].reverse()
                with self.assertRaises(ValueError):
                    report.old.check_run(data,self.builds[study]["modules"],{},study)

    def test_layout_masks(self):
        for name in report.s.TYPES:
            init,body,count = report.s.layout(name,130)
            self.assertEqual(len(init),count*2)
            for op in init+body:
                if op.startswith("i8x16.shuffle "):
                    mask = list(map(int,op.split()[1:]))
                    self.assertEqual(len(mask),16)
                    self.assertTrue(all(0<=lane<32 for lane in mask))


if __name__=="__main__":
    unittest.main()
