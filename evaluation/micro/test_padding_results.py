"""Check the complete placement comparison and reject damaged evidence."""
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from evaluation.micro import padding_costs, padding_replay as replay, padding_runs as study
from evaluation.micro import padding_tables as tables, padding_trace as trace, two_fields


EXPECTED = (("200 / 0 / 0","0 / 200 / 0"),("157 / 43 / 0","80 / 120 / 0"))


class PlacementResults(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = replay.reports()

    def test_tables(self):
        report = (study.ROOT/"window_padding_results.md").read_text()
        for title,table in tables.tables(self.reports).items():
            self.assertEqual(report.count("## "+title+"\n"),1)
            self.assertIn(table,report)
        self.assertEqual(len(tables.PEERS),6)
        for clock,expected in zip(study.CLOCKS,EXPECTED,strict=True):
            cases = tables.comparisons(self.reports,clock)
            self.assertEqual(len(cases),200)
            self.assertEqual(tables.tally(tables.joint(r) for _,r in cases.values()),expected[0])
            self.assertEqual(tables.tally(two_fields.verdict(r["Slop","OldSlop"])
                                          for _,r in cases.values()),expected[1])
            for key in trace.PREVIOUS:
                for name in ("Clang","OldClang"):
                    self.assertEqual(two_fields.verdict(cases[key][1]["Slop",name]),"faster")

    def test_trace(self):
        recorded = json.loads((study.DEST/"traces.json").read_bytes())
        self.assertEqual(len(recorded),70)
        self.assertEqual(recorded,trace.collect())
        for program in study.PROGRAMS:
            visits = sum(v[program]["visits"] for v in recorded.values())
            self.assertEqual(visits,230464 if program.endswith("Slop") else 232704)
            expected = {"OldSlop":97952,"OldClang":75072,"OldGCC":98880,"OldRust":98880}
            self.assertEqual(sum(v[program]["crosses"] for v in recorded.values()),expected.get(program,0))
        _,pair = next(trace.inputs())
        with self.assertRaises(ValueError):
            trace.inspect("Clang",*pair,[dict(RDI=0,RSI=8,RDX=8)])

    def test_controls(self):
        raw = json.loads(padding_costs.DEST.read_bytes())
        self.assertEqual(raw["hosts"].keys(),study.SEEDS.keys())
        for key,info in self.reports.items():
            for a,b in zip(raw["hosts"][key],info["observations"],strict=True):
                self.assertEqual(a["seed"],b["seed"])
                self.assertTrue(b["readings"]>1 and b["gaps"] and b["risks"])
                self.assertGreaterEqual(a["smallest_observed_step_ns"],a["clock_resolution_ns"])
                self.assertEqual((b["cpu"],b["observer_cpus"]),(10,[6]))
        self.assertEqual(raw["costs"].keys(),set(study.PROGRAMS))
        for row in raw["costs"].values():
            self.assertEqual(row.keys(),set(padding_costs.COUNTERS))
            for value in row.values():
                self.assertEqual(value["count"],96000)
                self.assertTrue(0<=value["low"]<=value["median"]<=value["high"])

    def test_changed_run(self):
        report = self.reports["small"]
        batch = study.cases("small")
        _,path = replay.paths(study.DEST,"small")
        with TemporaryDirectory() as root:
            _,bad = replay.paths(Path(root),"small")
            bad.write_bytes(path.read_bytes()[:-1])
            with self.assertRaisesRegex(ValueError,"changed samples"):
                replay.estimate(Path(root),"small",report,batch)
        with lzma.open(path,"rb") as stream:
            rows = json.loads(stream.readline(replay.MAX+1))
        seed = study.SEEDS["small"][0]
        sample = rows[0][2][0][1]
        original = sample.copy()
        for key,value,error in (("output","bad","wrong reply"),("exit",1,"wrong reply"),
                                ("prepared_ns",sample["wall_ns"]+1,"wrong timing boundaries")):
            sample.update(original)
            sample[key] = value
            with self.assertRaisesRegex(ValueError,error):
                study.pairs(rows,batch,seed)
