"""Exercise validation of weights, schedules, listings and fair comparisons."""
from copy import deepcopy
import unittest

import channel_report as report


class Channels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta,cls.code,cls.trials,_ = report.validate()

    def test_schedules(self):
        for names in report.TRIALS.values():
            for reverse in (False,True):
                rows = report.r.orders(names,reverse)
                for column in zip(*rows,strict=True):
                    self.assertCountEqual(column,names)
                self.assertCountEqual([(x,y) for row in rows for x,y in zip(row,row[1:])],
                                      [(x,y) for x in names for y in names if x!=y])

    def test_code(self):
        for name in self.meta["modules"]:
            meta = deepcopy(self.meta)
            meta["modules"][name]["maps"]["intensity"]["listing"] = "x"
            with self.subTest(name=name), self.assertRaises(ValueError):
                report.check_build(meta,self.code)
        meta = deepcopy(self.meta)
        meta["modules"]["Slop"]["maps"]["clip"]["index"] += 1
        with self.assertRaises(ValueError):
            report.check_build(meta,self.code)

    def test_measurements(self):
        for tag in report.TRIALS:
            for change in ("copy","order","words","samples","nan","base","driver","binary"):
                data = deepcopy(self.trials[tag])
                case = data["engines"]["reverse"]["node"]["results"]["intensity"]
                match change:
                    case "copy": data["modules"]["Copy"]["sha256"] = "x"
                    case "order": data["orders"]["reverse"][0].reverse()
                    case "words": case["checkedWords"] -= 1
                    case "samples": case["samples"]["Original"].pop()
                    case "nan": case["samples"]["Reset"][2] = float("nan")
                    case "base": data["modules"]["Original"]["base"] = 131072
                    case "driver": data["sources"].pop("driver.js")
                    case "binary": data["modules"][report.TRIALS[tag][-3]]["sha256"] = "x"
                with self.subTest(tag=tag,change=change), self.assertRaises(ValueError):
                    report.check_run(tag,data,self.meta["modules"],{})

    def test_chromium_code(self):
        info = report.prior.read(report.ROOT/"chromium.json")
        version = self.trials["first"]["engines"]["forward"]["chromium"]["version"]
        for name in report.chromium.NAMES:
            for change in ("index","sha256","bytes"):
                data = deepcopy(info)
                data["modules"][name][change] = -1
                with self.subTest(name=name,change=change), self.assertRaises(ValueError):
                    report.chromium.check(data,self.meta["modules"],version)

    def test_moved_constants(self):
        m = dict.fromkeys(report.build.ALL,10)
        m.update({"Slop":9,"Copy":9,"C dot moved":8})
        check = report.prior.verdict
        self.assertEqual(check([m]*4,report.CLANG),"lead")
        self.assertEqual(check([m]*4,report.EXPANDED),"loss")
        self.assertEqual(check([m]*3+[dict(m,Copy=8)],report.EXPANDED),"uncertain")
        self.assertEqual(check([dict.fromkeys(m,10)]*4,report.EXPANDED),"tie")


if __name__=="__main__":
    unittest.main()
