"""Check the weighted dot masks and reject changes to archived comparisons."""
from copy import deepcopy
import unittest

import weight_report as report


class WeightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builds,cls.trials,_ = report.validate()
        cls.previous = report.previous()
        cls.sdk = report.footprint.verify()[1]["filters-batch-u8-simd.wasm"]

    def test_published(self):
        report.published()

    def test_modules(self):
        for study,name,key in ((report.b,"Slop","intensity"),(report.b,"Slop","choose"),
                               (report.b,"C","intensity"),(report.b,"C shifted","middle"),
                               (report.p,"Overlap","intensity"),(report.s,report.SELECTED,"intensity")):
            builds = {k:deepcopy(value) for k,value in self.builds.items()}
            builds[study]["modules"][name]["maps"][key]["listing"] = "a"*64
            with self.assertRaises(ValueError):
                report.common.check_paths(builds,self.previous,self.sdk,report.STUDIES,report.SELECTED)

    def test_controls(self):
        for study,_ in report.STUDIES:
            for edit in ("passes","copy","guard","order","output"):
                data = deepcopy(self.trials[study][1])
                row = data["engines"]["reverse"]["webkit"]["results"]["intensity"]
                if edit=="passes":
                    data["passes"] *= 2
                elif edit=="copy":
                    row["samples"]["C copy"].pop()
                elif edit=="guard":
                    row["checkedBytes"] -= 16
                elif edit=="output":
                    row["hash"] ^= 1
                else:
                    data["orders"]["forward"][0].reverse()
                with self.assertRaises(ValueError):
                    report.common.old.check_run(data,self.builds[study]["modules"],{},study)

    def test_masks(self):
        init,body,count = report.s.kernel(report.SELECTED)
        self.assertEqual(count,16)
        masks = {init[i+1]:list(map(int,op.split()[2:]))
                 for i,op in enumerate(init) if op.startswith("v128.const i8x16")}
        loads = [int(op.split("=")[1].split()[0]) for op in body if op.startswith("v128.load")]
        self.assertEqual(loads,[0,12,24,32])
        swizzles = [body[i-1].replace("get","set") for i,op in enumerate(body) if op=="i8x16.swizzle"]
        self.assertEqual(len(swizzles),8)
        for i,offset in enumerate(loads):
            self.assertLessEqual(offset+16,48)
            first,last = (masks[slot] for slot in swizzles[2*i:2*i+2])
            for j in range(4):
                base = 12*i+3*j-offset
                self.assertEqual(first[4*j:4*j+4],[base,128,base+1,128])
                self.assertEqual(last[4*j:4*j+4],[base+2,128,128,128])


if __name__=="__main__":
    unittest.main()
