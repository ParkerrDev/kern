"""Check all paths against the row model and reject incomplete trials or changed code."""
from copy import deepcopy
import gzip
import json
import unittest

from test_window_resume import fixture,model
import window_triples_report as report


def audit_row(group,engine,key):
    """Derive margins directly from each set of four samples, in both clock units."""
    columns = ("prior","c","zig","c_recent","c_lanes","c_resume","c_sparse","c_pairs","c_triples","rust")
    raw,gaps = [],[]
    zeros = 0
    for layout in ("open","reserved"):
        for order in ("forward","reverse"):
            observed = {}
            gap = 0
            for panel in ("simple","languages","groups","singles","updates"):
                trial = group[panel+"-"+layout]["engines"][order][engine]["results"][key]
                medians = {}
                for name,times in trial["samples"].items():
                    a,b = sorted(times)[1:3]
                    medians[name.lower().replace(" ","_")] = (a+b)/2
                    zeros += times.count(0)
                control = medians.pop("slop")
                gap = max(gap,abs(medians.pop("slop_b")-control))
                for name,t in medians.items():
                    observed[name] = (t-control,round(t*2e6)-round(control*2e6))
            for name,peers in (("previous_seven",columns[1:-2]),("all_nine",columns[1:])):
                observed[name] = tuple(map(min,zip(*(observed[p] for p in peers))))
            raw.append(observed)
            gaps.append(gap)
    field = [r["all_nine"][0] for r in raw]
    values = {"min_margin_ms":min(field),"max_margin_ms":max(field),"max_duplicate_gap_ms":max(gaps)}
    result = {"zero_samples":str(zeros),**{k:f"{v:.9f}" for k,v in values.items()}}
    for col in (*columns,"previous_seven","all_nine"):
        d = [(r[col][0],r[col][1],g,round(g*2e6)) for r,g in zip(raw,gaps,strict=True)]
        score = "uncertain"
        if all(x>g and y>h for x,y,g,h in d):
            score = "lead"
        elif all(x<-g and y<-h for x,y,g,h in d):
            score = "loss"
        elif all(x==0 for x,_,_,_ in d):
            score = "tie"
        result[col] = "uncertain" if zeros else score
    return result


class Triples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,_,cls.optimized,cls.elapsed = report.validate()

    def test_fixtures(self):
        paths = report.read(report.ROOT/"trace.json")
        for key in ("gaps","couple","dense","steps","patches","salt","spray","rare","twins",
                    "mist","shower","triplets","steady","broken","quartets"):
            totals,flags = fixture(key)
            self.assertEqual(totals,(report.REJECTED[key],report.HASHES["i32"][key],
                                     report.HASHES["i64"][key]))
            for word,width in report.old.WIDTHS.items():
                self.assertEqual(paths[word][key]["Prior"],model(flags,width,True,paired=True))
                self.assertEqual(paths[word][key]["Slop"],model(flags,width,True,consecutive=True))

    def test_counts(self):
        for scored,expected in ((True,(20480,81920)),(False,(3136,12544))):
            trials = [report.shared.counts(d) for group in self.runs.values() for tag,d in group.items()
                      if (tag in report.PANELS)==scored]
            self.assertEqual(tuple(map(sum,zip(*trials)))[:2],expected)
        self.assertEqual(len(self.elapsed),216)
        self.assertEqual(len(list(report.comparisons(self.runs))),256)
        peers = [n for names in report.b.PANELS.values() for n in names if n not in ("Slop","Slop B")]
        self.assertCountEqual(peers,[*report.b.PEERS,"Prior"])
        for names in report.b.PANELS.values():
            self.assertEqual([n for n in names if n not in peers],["Slop","Slop B"])
            self.assertEqual(len(names),4)

    def test_csv(self):
        with (report.ROOT/"comparisons.csv").open(newline="") as source:
            rows = list(report.csv.DictReader(source))
        self.assertEqual(len(rows),256)
        self.assertEqual(sum(int(r["held_out"]) for r in rows),24)
        self.assertEqual(len({(r["width"],r["engine"],r["input"]) for r in rows}),256)
        for row in rows:
            group = self.runs[row["width"]]
            audit = audit_row(group,row["engine"],row["input"])
            self.assertEqual(audit,{k:row[k] for k in audit},msg=(row["width"],row["engine"],row["input"]))

    def test_previous_counts(self):
        paths = report.read(report.ROOT/"trace.json")
        for word,group in report.read(report.b.HISTORY/"trace.json").items():
            for key,data in group.items():
                self.assertEqual(paths[word][key]["Prior"],data["Slop"])

    def test_changed_traces(self):
        paths = report.read(report.ROOT/"trace.json")
        for name,slot,value in (("Slop",0,0),("Slop",1,-1),("Slop",2,300000),("Slop",3,200000),
                                ("Slop",4,80000),("Slop",5,50000),("Slop",6,7),("Slop",7,50000),("Slop",8,50000),
                                ("Prior",2,-1),("Prior",4,-1),("Prior",5,50000),
                                ("Prior",7,50000),("Prior",8,50000)):
            bad = deepcopy(paths)
            bad["i32"]["spray"][name][slot] = value
            with self.assertRaises(ValueError):
                report.trace.check(bad,report.REJECTED)
        del paths["i64"]["triplets"]
        with self.assertRaises(ValueError):
            report.trace.check(paths)

    def test_trials(self):
        for tag,change in (
                ("updates-reserved",lambda t:t["pages"].pop()),
                ("languages-open",lambda t:t["pages"].append(1)),
                ("updates-open",lambda t:t["results"]["triplets"].update(hash=0)),
                ("languages-reserved",lambda t:t["results"]["spray"]["samples"]["Slop B"].pop()),
                ("languages-open",lambda t:t["results"]["mist"].update(checkedWords=0)),
                ("updates-open",lambda t:t["results"]["shower"]["samples"].pop("C pairs")),
                ("triple",lambda t:t["results"]["salt"].update(rejected=0)),
                ("shifted",lambda t:t["creation"].reverse()),
                ("compact",lambda t:t["results"]["twins"]["samples"]["Plain"].pop())):
            trial = deepcopy(self.runs["i32"][tag])
            change(trial["engines"]["reverse"]["webkit"])
            with self.assertRaises(ValueError,msg=tag):
                report.check_run("i32",tag,trial,self.builds["i32"],{})

    def test_programs(self):
        report.check_sdk(self.builds)
        raw = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))
        for name in ("Slop","Prior","Plain","Zig","C pairs"):
            bad = deepcopy(self.builds)
            bad["i64"]["modules"][name]["sha256"] = "0"*64
            if name in ("Slop","Prior"):
                with self.assertRaises(ValueError):
                    report.check_sdk(bad)
            with self.assertRaises(ValueError):
                report.check_build(bad,raw,self.optimized)
        changed = deepcopy(self.optimized)
        changed["i32"]["open"]["Slop"]["lines"].pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,changed)
        next(iter(raw.values())).pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,self.optimized)

    def test_load_displacements(self):
        a = ("1a9 vmovupsx -0x120(%r12), %xmm0","1a9 vmovupsx -0x220(%r12), %xmm0")
        b = ("1b7 vmovupsx -0x110(%r12), %xmm2","1b7 vmovupsx -0x210(%r12), %xmm2")
        self.assertTrue(report.moved_loads("open",[a,b]))
        for old,new in (("210","200"),("xmm2","xmm1"),("r12","r10"),("1b7","1b8"),("upsx","apsx")):
            self.assertFalse(report.moved_loads("open",[a,(b[0],b[1].replace(old,new))]))

    def test_local_margins(self):
        def score(zig,pairs,others,gap=1,zero=False):
            groups = {"loops":{"Slop":10,"Prior":12,"Zig":zig},
                      "vectors":{"Slop":2,"C pairs":pairs}}
            return report.verdict([("open","forward",groups,gap,zero)]*4,others)
        both = ("Zig","C pairs")
        self.assertEqual(score(12,4,both),"lead")
        self.assertEqual(score(8,4,both),"loss")
        self.assertEqual(score(14,2,both),"tie")
        self.assertEqual(score(12,3,both),"uncertain")
        self.assertEqual(score(12,3+1e-8,both),"uncertain")
        self.assertEqual(score(12,4,both,zero=True),"uncertain")
        self.assertEqual(score(5,0,("Prior",)),"lead")

    def test_clock_precision(self):
        for group in self.runs.values():
            for engine in report.b.ENGINES:
                for key in report.b.KEYS:
                    for tag,side,medians,gap,_ in report.schedules(group,engine,key):
                        gaps = []
                        for panel,m in medians.items():
                            raw = report.shared.samples(group,panel+"-"+tag,side,engine,key)
                            ticks = {}
                            for name,t in m.items():
                                samples = sorted(round(x*1_000_000) for x in raw[name])
                                ticks[name] = sum(samples[1:3])
                                self.assertEqual(round(t*2_000_000),ticks[name])
                            gaps.append(abs(ticks["Slop"]-ticks["Slop B"]))
                        self.assertEqual(round(gap*2_000_000),max(gaps))


if __name__=="__main__":
    unittest.main()
