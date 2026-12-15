"""Exercise the archived diagnoses, matched schedules and optimization controls."""
from copy import deepcopy
import gzip
import json
import unittest

import window_report as report


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.webkit = report.validate()
        cls.code = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))

    def test_tables(self):
        report.published()
        rows = list(report.comparisons(self.runs))
        self.assertEqual(len(rows),40)
        for row in rows:
            if row[-1]:
                self.assertEqual(row[3:6],["uncertain"]*3)
        self.assertEqual(sum(len(tag.NAMES)*len(tag.KEYS)*len(run["engines"]["forward"])*2
                             for trials in self.runs.values()
                             for key,run in trials.items() for tag in [report.TAGS[key]]),2432)

    def test_builds(self):
        for issue in ("previous","peer","control","instructions","strategy","webkit","index"):
            meta,opt = deepcopy(self.builds),deepcopy(self.webkit)
            modules = meta["i32"]["modules"]
            if issue=="previous":
                modules["Prior"]["bytes"] -= 1
            elif issue=="peer":
                modules["Zig"]["sha256"] = "0"*64
            elif issue=="instructions":
                modules["Fill"]["maps"]["batch"]["listing"] = "0"*64
            elif issue=="control":
                modules["C++"]["bytes"] += 1
            elif issue=="strategy":
                meta["i32"]["generated"]["bytes"] += 1
            elif issue=="index":
                opt["i64"]["Slop"]["index"] -= 1
            else:
                opt["i32"]["C groups"]["lines"].pop()
            with self.assertRaises(ValueError):
                report.check_build(meta,self.code,opt)

    def test_raw_trials(self):
        for word,group in self.runs.items():
            for tag,original in group.items():
                for issue in ("source","order","count","answer","guard","rejected","host","raw","control"):
                    trial = deepcopy(original)
                    row = trial["engines"]["reverse"]["node"]["results"]["scattered"]
                    if issue=="source":
                        trial["sources"].clear()
                    elif issue=="order":
                        trial["orders"]["reverse"][0].reverse()
                    elif issue=="count":
                        row["samples"]["Prior"].pop()
                    elif issue=="answer":
                        row["hash"] ^= 1
                    elif issue=="guard":
                        row["checkedWords"] -= 4
                    elif issue=="rejected":
                        row["rejected"] -= 1
                    elif issue=="host":
                        trial["conditions"]["samples"] = 0
                    elif issue=="raw":
                        row["samples"]["C"][0] = -1
                    else:
                        trial["modules"]["Prior B"]["base"] = 131072
                    with self.assertRaises(ValueError):
                        report.check_run(word,tag,trial,self.builds[word],{})

    def test_new_peers_affect_score(self):
        row = {n:4 for n in report.b.NAMES}
        row.update(Slop=2,**{"Slop B":2,"C select":1})
        self.assertEqual(report.verdict([row],report.old.PEERS,report.b),"lead")
        self.assertEqual(report.verdict([row],report.b.PEERS,report.b),"loss")
        row["C groups B"] = 5
        self.assertEqual(report.verdict([row],report.b.PEERS,report.b),"uncertain")


if __name__=="__main__":
    unittest.main()
