"""Replay local process, marker, layout and compiler evidence."""
from collections import Counter
import json
from unittest import TestCase

from evaluation.micro import digest, input_costs as costs, input_layout, input_pages as plan
from evaluation.micro import input_tables, lookahead_replay, word_summary as word


class InputResults(TestCase):
    def test_report(self):
        text = (plan.ROOT/"input_results.md").read_text()
        for table in input_tables.tables():
            self.assertIn(table,text)
        inner,outer = lookahead_replay.load(costs.DEST,plan)
        for reports,expected in ((outer,(56,0,0)),(inner,(47,8,1))):
            decisions = [row for v in reports.values() for row in word.records(v).values()]
            counts = Counter(word.joint(row) for row in decisions)
            self.assertEqual(tuple(counts[k] for k in word.DIRECTIONS),expected)
            self.assertEqual(sum(r["Prior"]=="faster" for r in decisions),21 if reports is outer else 0)
            self.assertFalse(any(r["Prior"]=="slower" for r in decisions))
        hosts = json.loads((costs.DEST/"hosts.json").read_bytes())
        for name,report in inner.items():
            self.assertEqual(report["inputs"]["prior"],plan.COMPILERS["Prior"])
            for host,note in zip(hosts[name],report["observations"],strict=True):
                self.assertEqual(host["samples"],note["samples"])
                self.assertEqual(host["risks"],note["risks"])
                self.assertNotIn(note["cpu"],host["observer_cpus"])
                self.assertGreater(host["readings"],1)

    def test_costs(self):
        data,results = costs.load()
        self.assertEqual(len(results),2)
        for run in data["runs"]:
            self.assertEqual(sum(len(group) for group in run["rows"].values()),56*5)
            self.assertEqual(len(run["builds"]),246)
            self.assertGreater(run["host"]["samples"],1)
        for tag,name in (("Full","Kern"),("Prior","Prior")):
            self.assertEqual(data["compilers"][tag]["sha256"],plan.COMPILERS[name])
        data["runs"][0]["builds"].pop()
        with self.assertRaisesRegex(ValueError,"different cost samples"):
            costs.replay(data)

    def test_layout(self):
        data = json.loads((costs.DEST/"layout.json").read_bytes())
        packet,reply = plan.records()["prepared","211-packed-29"]
        self.assertEqual(data["request"],digest(packet.packet))
        self.assertEqual(data["reply"],digest(reply))
        self.assertEqual(Counter(w for _,w in data["changes"]),
                         dict(zip(input_layout.FIELDS,(5,9,4,4,2,4,1),strict=True)))
        for key,offset in zip(("Kern","Prior","GCC","Clang","Rust"),(0,16,160,112,16),strict=True):
            reads = data["reads"][key]
            self.assertEqual(reads[0][0],offset)
            self.assertEqual(sum(n for _,_,n in reads),len(packet.packet))
            self.assertTrue(all(0<=n<=limit for _,limit,n in reads))
            self.assertEqual(reads[-1][-1],0)
        with self.assertRaisesRegex(ValueError,"unexpected changed field"):
            input_layout.changes(bytes(14346),bytes([1])+bytes(14345))
