"""Check the schedules and the gates on measurements and machine code."""
from copy import deepcopy
import unittest

import pair_report as report


class MedianPairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta,cls.code,cls.trials,_ = report.validate()

    def test_position_and_neighbours(self):
        for names in report.TRIALS.values():
            for reverse in (False, True):
                rows = report.r.orders(names,reverse)
                for column in zip(*rows,strict=True):
                    self.assertCountEqual(column,names)
                self.assertCountEqual([(x,y) for row in rows for x,y in zip(row,row[1:])],
                                      [(x,y) for x in names for y in names if x!=y])

    def test_binaries_and_code(self):
        for name in ("Original","C lanes","Slop","C SIMD","Rust"):
            meta = deepcopy(self.meta)
            meta["modules"][name]["maps"]["median64"]["listing"] = "x"
            with self.subTest(name=name), self.assertRaises(ValueError):
                report.check_build(meta,self.code)
        meta = deepcopy(self.meta)
        meta["modules"]["Slop"]["maps"]["choose64"]["index"] += 1
        with self.assertRaises(ValueError):
            report.check_build(meta,self.code)

    def test_missing_or_mismatched(self):
        for tag in report.TRIALS:
            for change in ("identity","order","version","words","empty","nan"):
                data = deepcopy(self.trials[tag])
                trial = data["engines"]["reverse"]["node"]
                case = next(iter(trial["results"].values()))
                match change:
                    case "identity": data["modules"]["Copy"]["sha256"] = "x"
                    case "order": data["orders"]["forward"][0].reverse()
                    case "version": trial["version"] = "other"
                    case "words": case["checkedWords"] -= 1
                    case "empty": case["samples"]["Original"].pop()
                    case "nan": case["samples"]["Reset"][2] = float("nan")
                with self.subTest(tag=tag,change=change), self.assertRaises(ValueError):
                    report.check_run(tag,data,self.meta["modules"],{})

    def test_matched_claim(self):
        first = dict.fromkeys(report.build.ALL,10)
        first.update({"Slop":9,"Copy":9,"C lanes":8})
        self.assertEqual(report.verdict([first]*4,report.r.fb.PEERS),"lead")
        self.assertEqual(report.verdict([first]*4,report.build.RANK),"loss")
        changed = dict(first,Copy=8)
        self.assertEqual(report.verdict([first]*3+[changed],report.build.RANK),"uncertain")


if __name__=="__main__":
    unittest.main()
