"""Reject changed controls, missing checks and misleading timing summaries."""
from copy import deepcopy
import gzip
import json
import unittest

import rolling_report as report


class Rolling(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_ = report.validate()
        cls.code = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))

    def test_report(self):
        report.published()
        rows = list(report.comparisons(self.runs))
        self.assertEqual(len(rows),24)
        self.assertTrue(any(row[-1] for row in rows))
        for row in rows:
            if row[-1]:
                self.assertEqual(row[3:6],["uncertain"]*3)

    def test_builds(self):
        for issue in ("old","peer","wrong","code","inputs"):
            builds = deepcopy(self.builds)
            meta = builds["i32"]
            modules = meta["modules"]
            if issue=="code":
                modules["Slop"]["maps"]["batch"]["listing"] = "0"*64
            elif issue=="inputs":
                meta["sources"].clear()
            elif issue=="wrong":
                modules["Group16"]["maps"]["batch"]["export"] = "push"
            else:
                modules["Prior" if issue=="old" else "Zig"]["bytes"] += 1
            with self.assertRaises(ValueError):
                report.check_build(builds,self.code)

    def test_schedules(self):
        for word,runs in self.runs.items():
            for tag,run in runs.items():
                for issue in ("order","duplicate","hash","rejections","guard","count","timing","source","host"):
                    data = deepcopy(run)
                    row = data["engines"]["reverse"]["node"]["results"]["edges"]
                    if issue=="order":
                        data["orders"]["forward"][0].reverse()
                    elif issue=="duplicate":
                        data["modules"]["Prior B"]["base"] += 65536
                    elif issue=="hash":
                        row["hash"] ^= 1
                    elif issue=="rejections":
                        row["rejected"] -= 1
                    elif issue=="guard":
                        row["checkedWords"] -= 4
                    elif issue=="count":
                        row["samples"]["Prior"].pop()
                    elif issue=="timing":
                        row["samples"]["Prior"][0] = float("nan")
                    elif issue=="source":
                        data["sources"].clear()
                    else:
                        data["conditions"]["samples"] = 0
                    with self.assertRaises(ValueError):
                        report.check_run(word,tag,data,self.builds[word],{})

    def test_verdict(self):
        def entry(ms):
            return {"Slop":2,"Slop B":2.25,"Prior":ms,"Prior B":ms,"C":2,"C++":2}
        for a,b,expected in [(1,1,"loss"),(3,3,"lead"),(2,2,"tie"),(2.25,3,"uncertain"),(1,3,"uncertain")]:
            self.assertEqual(report.verdict([entry(a),entry(b)],["Prior"],report.b),expected)


if __name__=="__main__":
    unittest.main()
