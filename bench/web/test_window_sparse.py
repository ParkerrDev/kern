"""Check both sparse update paths and reject altered controls or trial layouts."""
from copy import deepcopy
import gzip
import json
import unittest

from test_window_resume import fixture,model
import window_sparse_report as report


class Sparse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.optimized,cls.elapsed = report.validate()

    def test_fixtures(self):
        paths = report.read(report.ROOT/"trace.json")
        for key in ("gaps","couple","dense","steps","patches","salt","spray","rare","twins"):
            totals,flags = fixture(key)
            self.assertEqual(totals,(report.REJECTED[key],report.HASHES["i32"][key],
                                     report.HASHES["i64"][key]))
            for word,width in report.old.WIDTHS.items():
                scans,_,skipped,individual = model(flags,width,True)
                self.assertEqual(paths[word][key]["Prior"],[scans,skipped//(32//width),0,0,individual])
                self.assertEqual(paths[word][key]["Slop"],model(flags,width,True,sparse=True))

    def test_counts(self):
        for scored,expected in ((True,(9984,59904)),(False,(960,3840))):
            trials = [report.shared.counts(d) for group in self.runs.values() for tag,d in group.items()
                      if (tag in report.PANELS)==scored]
            self.assertEqual(tuple(map(sum,zip(*trials)))[:2],expected)
        self.assertEqual(len(self.elapsed),88)
        self.assertEqual(len(list(report.comparisons(self.runs))),208)
        peers = [n for names in report.b.PANELS.values() for n in names if n in report.b.PEERS]
        self.assertCountEqual(peers,report.b.PEERS)
        for names in report.b.PANELS.values():
            self.assertEqual([n for n in names if n not in peers],["Slop","Prior","Slop B"])

    def test_traces(self):
        paths = report.read(report.ROOT/"trace.json")
        for name,slot,value in (("Slop",0,0),("Slop",1,-1),("Slop",2,40000),("Slop",3,100000),
                                ("Prior",2,1),("Prior",3,1),("Prior",4,7)):
            bad = deepcopy(paths)
            bad["i32"]["salt"][name][slot] = value
            with self.assertRaises(ValueError):
                report.trace.check(bad,report.REJECTED)
        del paths["i64"]["rare"]
        with self.assertRaises(ValueError):
            report.trace.check(paths)

    def test_trials(self):
        for tag,change in (
                ("vectors-reserved",lambda t:t["pages"].pop()),
                ("loops-open",lambda t:t["pages"].append(1)),
                ("vectors-open",lambda t:t["results"]["twins"].update(hash=0)),
                ("loops-reserved",lambda t:t["results"]["spray"]["samples"]["Slop B"].pop()),
                ("loops-open",lambda t:t["results"]["rare"].update(checkedWords=0)),
                ("retry",lambda t:t["results"]["salt"].update(rejected=0)),
                ("hit",lambda t:t["creation"].reverse()),
                ("nest",lambda t:t["results"]["dense"]["samples"]["Outer"].pop())):
            trial = deepcopy(self.runs["i32"][tag])
            change(trial["engines"]["reverse"]["webkit"])
            with self.assertRaises(ValueError,msg=tag):
                report.check_run("i32",tag,trial,self.builds["i32"],{})

    def test_programs(self):
        report.check_sdk(self.builds)
        raw = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))
        for name in ("Slop","Prior","Outer","Zig","C sparse"):
            bad = deepcopy(self.builds)
            bad["i64"]["modules"][name]["sha256"] = "0"*64
            if name in ("Slop","Prior"):
                with self.assertRaises(ValueError):
                    report.check_sdk(bad)
            with self.assertRaises(ValueError,msg=name):
                report.check_build(bad,raw,self.optimized)
        changed = deepcopy(self.optimized)
        changed["i32"]["open"]["Slop"]["lines"].pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,changed)
        next(iter(raw.values())).pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,self.optimized)

    def test_sub_nanosecond_separation(self):
        for direction,outcome in ((1,"lead"),(-1,"loss")):
            for scale,expected in ((1e-8,"uncertain"),(1e-6,outcome)):
                t = 1.55+direction*(0.15+scale)
                groups = {"loops":{"Slop":1.55,"Zig":t}}
                trials = [("reserved","forward",groups,0.15,False)]*4
                self.assertEqual(report.raw_verdict(trials,("Zig",)),outcome)
                self.assertEqual(report.verdict(trials,("Zig",)),expected)

    def test_precision_check(self):
        for group in self.runs.values():
            for engine in report.b.ENGINES:
                for key in report.b.KEYS:
                    for tag,side,medians,gap,_ in report.schedules(group,engine,key):
                        gaps = []
                        for panel,m in medians.items():
                            raw = report.shared.samples(group,panel+"-"+tag,side,engine,key)
                            # Sorting integer nanoseconds and adding the middle two
                            # gives the exact median in half-nanosecond units.
                            for name,t in m.items():
                                samples = sorted(round(x*1_000_000) for x in raw[name])
                                self.assertEqual(round(t*2_000_000),sum(samples[2:4]))
                            gaps.append(abs(round(m["Slop"]*2_000_000)-round(m["Slop B"]*2_000_000)))
                        self.assertEqual(round(gap*2_000_000),max(gaps))

    def test_prior_in_both_groups(self):
        def score(first,second,gap=1,zero=False,others=("Prior",)):
            groups = {"loops":{"Slop":10,"Prior":first,"Zig":12},
                      "vectors":{"Slop":3,"Prior":second,"C sparse":5}}
            return report.verdict([("open","forward",groups,gap,zero)]*4,others)
        self.assertEqual(score(12,5),"lead")
        self.assertEqual(score(8,1),"loss")
        self.assertEqual(score(10,3),"tie")
        self.assertEqual(score(8,5),"uncertain")
        self.assertEqual(score(12,1),"uncertain")
        self.assertEqual(score(11,5),"uncertain")
        self.assertEqual(score(12,5,zero=True),"uncertain")
        self.assertEqual(score(0,0,others=("Zig","C sparse")),"lead")
        self.assertEqual(score(0,0,gap=2,others=("Zig","C sparse")),"uncertain")


if __name__=="__main__":
    unittest.main()
