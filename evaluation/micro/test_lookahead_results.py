"""Validate the archived timing boundaries and compact path selection."""
import json
import unittest

from evaluation.micro import lookahead, lookahead_memory, lookahead_replay as archive
from evaluation.micro import lookahead_trace as trace, lookahead_tables, word_reads


class LookaheadResults(unittest.TestCase):
    def test_result_tables(self):
        text = (archive.ROOT/"lookahead_results.md").read_text()
        for table in lookahead_tables.tables():
            self.assertIn(table,text)
        inner,outer = archive.load(archive.DEST)
        self.assertEqual(sum(len(s["verdicts"]) for s in inner.values()),216*4)
        for name,study in lookahead.STUDIES.items():
            cases = study.programs()
            markers = {f"prepared/{k}/{p}" for _,k in cases for p in lookahead.IMAGES}
            rows = outer[name]["marker_shares"]
            self.assertEqual(len(rows),2)
            for values in rows:
                self.assertEqual(values.keys(),markers)
                self.assertTrue(all(0<v<=1 for v in values.values()))

    def test_memory(self):
        text = (archive.ROOT/"lookahead_results.md").read_text()
        runs = lookahead_memory.load()
        for table in lookahead_memory.tables(runs):
            self.assertIn(table,text)
        self.assertEqual(len(runs),2)
        for run in runs:
            self.assertEqual(sum(len(rows) for rows in run["rows"].values()),216*5)
        runs[0]["rows"]["early"].pop()
        with self.assertRaisesRegex(ValueError,"changed memory samples"):
            lookahead_memory.replay(runs)

    def test_coverage(self):
        rows = json.loads((archive.DEST/"traces.json").read_bytes())
        selected = {key for study in lookahead.STUDIES.values() for _,key in study.programs()}
        self.assertEqual(len(rows),496)
        self.assertEqual(len(selected),216)
        seen = set()
        for label,case,reply in trace.cases():
            self.assertNotIn(label,seen)
            seen.add(label)
            if label.split("/")[1] not in selected:
                self.assertIsNone(rows[label])
                continue
            self.assertEqual(rows[label].keys(),trace.LEADS.keys())
            for tag,lead in trace.LEADS.items():
                stats,ops = trace.compact(case,reply,lead)
                self.assertEqual(rows[label][tag],stats)
                self.assertEqual(stats["hint_groups"],len(reply)-33-lead)
                self.assertEqual(ops[-lead*3:],[0,1,6]*lead)
                self.assertEqual(len(ops),stats["hint_groups"]*7+lead*3)
        self.assertEqual(seen,rows.keys())

    def test_bound_and_tail(self):
        case,reply = lookahead.STUDIES["stride"].programs()["prepared","981-stride-0"]
        rows = []
        for index,(pos,step,last,_) in enumerate(word_reads.expected(case,reply),32):
            left = 4096+16+pos
            rows.append(dict(R15=4096,RDI=left,RSI=left+(1<<20),R12=index,RBX=pos,
                             R13=step,R14=last,R11=16*step,R10=last-16*step))
        trace.compact(case,reply,16,rows)
        with self.assertRaisesRegex(ValueError,"different lookahead"):
            trace.compact(case,reply,24,rows)
        with self.assertRaises(ValueError):
            trace.compact(case,reply,16,rows[:-1])
        rows[-16]["R10"] += step
        with self.assertRaisesRegex(ValueError,"different lookahead"):
            trace.compact(case,reply,16,rows)

    def test_host_and_programs(self):
        inner,_ = archive.load(archive.DEST)
        hosts = json.loads((archive.DEST/"hosts.json").read_bytes())
        self.assertEqual(hosts.keys(),inner.keys())
        for name,report in inner.items():
            for run,observed in zip(report["observations"],hosts[name],strict=True):
                self.assertEqual(run["samples"],observed["samples"])
                self.assertEqual(run["risks"],observed["risks"])
                self.assertEqual(len(observed["trace_sha256"]),64)
                self.assertGreater(observed["readings"],0)
            report["inputs"]["programs"]["prepared/Kern"]["image"] = lookahead.IMAGES["Prior"]
            with self.assertRaisesRegex(ValueError,"changed Kern image"):
                archive.bind(name,report)
