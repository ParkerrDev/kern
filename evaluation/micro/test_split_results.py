"""Tie the split prefix report to the input bytes, host notes and observed hint sites."""
from collections import Counter
import json
from unittest import TestCase

from evaluation.micro import digest, marker_memory, lookahead_replay as replay, split_hints as plan
from evaluation.micro import split_costs, split_tables, split_trace as trace, word_summary as word


class SplitResults(TestCase):
    def test_reports(self):
        text = (plan.ROOT/"split_results.md").read_text()
        for table in split_tables.tables():
            self.assertIn(table,text)
        inner,outer = replay.load(plan.DEST,plan)
        for reports,expected in ((inner,((13,267,0),(173,101,6))),(outer,((0,280,0),(280,0,0)))):
            rows = [r for report in reports.values() for r in word.records(report).values()]
            self.assertEqual(len(rows),280)
            for counts,values in zip(expected,([r["Prior"] for r in rows],map(word.joint,rows)),strict=True):
                totals = Counter(values)
                self.assertEqual(counts,tuple(totals[k] for k in word.DIRECTIONS))
        hosts = json.loads((plan.DEST/"hosts.json").read_bytes())
        self.assertEqual(hosts.keys(),plan.STUDIES.keys())
        for name,study in plan.STUDIES.items():
            report = inner[name]
            cases = study.programs()
            self.assertEqual(report["inputs"]["cases"],
                             {k:[digest(c.packet),digest(a)] for (_,k),(c,a) in cases.items()})
            labels = {f"prepared/{k}/{program}" for _,k in cases for program in plan.IMAGES}
            for shares,host,note in zip(outer[name]["marker_shares"],hosts[name],report["observations"],strict=True):
                self.assertEqual(shares.keys(),labels)
                self.assertTrue(all(0<v<=1 for v in shares.values()))
                self.assertEqual(host["samples"],note["samples"])
                self.assertEqual(host["risks"],note["risks"])
                self.assertNotIn(note["cpu"],host["observer_cpus"])
                self.assertGreater(host["readings"],1)

    def test_repeated_decisions(self):
        counts = Counter()
        for name in split_tables.GROUPS:
            if name in split_tables.FRESH:
                continue
            old = word.records(word.read(replay.DEST,name))
            new = word.records(word.read(plan.DEST,name))
            counts.update((word.joint(old[k]),word.joint(row)) for k,row in new.items())
        self.assertEqual(counts,{("faster","faster"):117,("faster","open"):6,("open","open"):88,
                                 ("open","faster"):2,("slower","open"):3})

    def test_address_selection(self):
        recorded = json.loads((plan.DEST/"traces.json").read_bytes())
        self.assertEqual(len(recorded),280)
        self.assertEqual(trace.collect(),recorded)
        selected = split_tables.coverage()
        self.assertEqual(len(selected),52)
        for tag in ("short","long"):
            self.assertEqual({k for k in selected if k.startswith(tag+"/")},
                             {tag+"/"+key for _,key in plan.STUDIES[tag].programs()
                              if key.endswith(("-25","-32")) and "-late3-" not in key})
        for name in ("visits","probes","redirected"):
            totals = [sum(r[build][name] for r in recorded.values()) for build in ("Prior","Kern")]
            self.assertEqual(totals,{"visits":[446987,446987],"probes":[0,95871],"redirected":[0,63821]}[name])

    def test_costs(self):
        data,times = split_costs.load()
        self.assertEqual(len(times),2)
        meta = word.read(plan.DEST,"early")["inputs"]
        self.assertEqual(data["originals"],{"Kern":meta["compiler"],"Prior":meta["prior"]})
        for run in data["runs"]:
            self.assertEqual(len(run["builds"]),242)
            self.assertEqual(sum(len(group) for group in run["rows"].values()),280*5)
        for stage in (0,1):
            for metric in range(3):
                deltas = []
                for name in plan.STUDIES:
                    medians = [marker_memory.medians(run,name,stage) for run in data["runs"]]
                    for key in medians[0]:
                        for run in medians:
                            item = run[key]
                            self.assertTrue(all(item["Kern"][metric]<item[p][metric] for p in ("GCC","Clang","Rust")))
                        deltas.append(tuple(run[key]["Kern"][metric]-run[key]["Prior"][metric] for run in medians))
                self.assertEqual(sum(min(pair)>0 for pair in deltas),12)
                self.assertEqual(sum(max(pair)<0 for pair in deltas),12)
                self.assertEqual((min(map(min,deltas)),max(map(max,deltas))),(-4,8))
        data["runs"][0]["builds"].pop()
        with self.assertRaisesRegex(ValueError,"different cost samples"):
            split_costs.replay(data)

    def test_changed_displacement(self):
        case,reply = plan.STUDIES["short"].programs()["prepared","153-late0-25"]
        row = dict(R15=4096,R12=32,R13=192,R11=16*192,RDX=5*192)
        pos,_,last,_ = next(trace.word_reads.expected(case,reply))
        row.update(RBX=pos,RDI=4096+16+pos,RSI=4096+16+pos+(1<<20),
                   R14=last,R10=last-16*192,RAX=5*192+23)
        with self.assertRaisesRegex(ValueError,"wrong second hint"):
            trace.inspect(case,reply,"Kern",[row])
