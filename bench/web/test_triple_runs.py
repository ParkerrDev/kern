"""Check the load experiments, control binaries and full and expanded comparisons."""
from copy import deepcopy
import unittest

import triple_report as report


class WordTriples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta,cls.code,cls.trials,_ = report.validate()

    def test_schedules(self):
        for names in report.TRIALS.values():
            for reverse in (False,True):
                orders = report.r.orders(names,reverse)
                for column in zip(*orders,strict=True):
                    self.assertCountEqual(column,names)
                self.assertCountEqual([(x,y) for row in orders for x,y in zip(row,row[1:])],
                                      [(x,y) for x in names for y in names if x!=y])

    def test_binaries_and_listings(self):
        for name in self.meta["modules"]:
            meta = deepcopy(self.meta)
            meta["modules"][name]["maps"]["middle"]["listing"] = "x"
            with self.subTest(name=name), self.assertRaises(ValueError):
                report.check_build(meta,self.code)
        meta = deepcopy(self.meta)
        meta["modules"]["Slop"]["maps"]["median64"]["index"] += 1
        with self.assertRaises(ValueError):
            report.check_build(meta,self.code)
        with self.assertRaises(ValueError):
            report.check_build(self.meta,dict(self.code,orphan=[]))

    def test_control_and_protocol(self):
        for tag in report.TRIALS:
            for change in ("identity","order","words","empty","nan","exports","source"):
                data = deepcopy(self.trials[tag])
                case = data["engines"]["reverse"]["node"]["results"]["middle"]
                match change:
                    case "identity": data["modules"]["Copy"]["sha256"] = "x"
                    case "order": data["orders"]["forward"][0].reverse()
                    case "words": case["checkedWords"] -= 1
                    case "empty": case["samples"]["Original"].pop()
                    case "nan": case["samples"]["Reset"][2] = float("nan")
                    case "exports": data["modules"]["Original"]["exports"]["middle"] = "map.choose"
                    case "source": data["sources"].pop("driver.js")
                with self.subTest(tag=tag,change=change), self.assertRaises(ValueError):
                    report.check_run(tag,data,self.meta["modules"],{})

    def test_expanded_outcomes(self):
        first = dict.fromkeys(report.build.ALL,10)
        first.update({"Slop":9,"Copy":9,"C transpose":8})
        check = report.prior.verdict
        self.assertEqual(check([first]*4,report.r.fb.PEERS),"lead")
        self.assertEqual(check([first]*4,report.EXPANDED),"loss")
        changed = dict(first,Copy=8)
        self.assertEqual(check([first]*3+[changed],report.EXPANDED),"uncertain")
        self.assertEqual(check([dict.fromkeys(first,10)]*4,report.EXPANDED),"tie")


if __name__=="__main__":
    unittest.main()
