"""Negative checks for the named integer study."""
from copy import deepcopy
import json
import unittest

import filter_report as report
import filter_runs as runs


class Filters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build, cls.code, cls.first = [json.loads((report.ROOT/name).read_text()) for name in report.FILES[:3]]

    def test_schedule(self):
        for reverse in (False, True):
            orders = runs.orders(reverse)
            for column in zip(*orders, strict=True):
                self.assertCountEqual(column, runs.NAMES)
            edges = [(a,b) for row in orders for a,b in zip(row,row[1:])]
            self.assertCountEqual(edges,[(a,b) for a in runs.NAMES for b in runs.NAMES if a!=b])

    def test_modules(self):
        for name in ("Copy","Slop","C++","Prior","Rust"):
            build = deepcopy(self.build)
            build["modules"][name]["maps"]["choose"]["listing"] = "0"*64
            with self.subTest(name=name), self.assertRaises(ValueError):
                report.check_build(build,self.code)
        code = deepcopy(self.code)
        next(iter(code.values())).pop()
        with self.assertRaises(ValueError):
            report.check_build(self.build,code)

    def test_coverage(self):
        for change in ("schedule","order","engine","sample","timing","short","binary","version"):
            first = deepcopy(self.first)
            trial = first["engines"]["forward"]["node"]
            row = trial["results"]["median64"]
            match change:
                case "schedule": first["engines"].pop("reverse")
                case "order": first["orders"]["forward"][0].reverse()
                case "engine": first["engines"]["reverse"].pop("webkit")
                case "sample": row["samples"]["Reset"].pop()
                case "timing": row["samples"]["Slop"][0] = float("nan")
                case "short": row["checkedWords"] -= 1
                case "binary": first["modules"]["Zig"] = first["modules"]["Rust"]
                case "version": trial["version"] = "other"
            with self.subTest(change=change), self.assertRaises(ValueError):
                report.check_run(first,self.build["modules"],{})

    def test_disagreement_and_controls(self):
        base = dict.fromkeys(runs.NAMES,10)
        faster = dict(base, Slop=8, Copy=8)
        slower = dict(base, Slop=11, Copy=11)
        self.assertEqual(report.verdict([base]*4),"tie")
        self.assertEqual(report.verdict([faster]*4),"lead")
        self.assertEqual(report.verdict([slower]*4),"loss")
        for changed in (slower,base,dict(faster,Copy=6),{**faster,"C++":12},dict(faster,Rust=7)):
            self.assertEqual(report.verdict([faster]*3+[changed]),"uncertain")
        self.assertEqual(report.verdict([dict(faster,Rust=7)]*4,prior=True),"lead")


if __name__ == "__main__":
    unittest.main()
