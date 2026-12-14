"""Challenge parallel build order and products even with a fresh record digest."""
from copy import deepcopy
import json
from threading import Barrier
import unittest
from unittest.mock import patch

from evaluation.builds import workspace as w


class Workspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(w.REPORT.read_bytes())

    def test_replay(self):
        self.assertEqual(w.verify(self.record),dict(scored=False,status="NOT_RUN",workspaces=8,
                                                   artifacts=32,checks=3272))
        for row in self.record["runs"]:
            self.assertEqual(len(row["jobs"]),17)
            self.assertLessEqual(row["peak"],row["workers"])
            self.assertEqual(len(row["checks"]),4)
        self.assertEqual(len({r["evidence"]["inputs"] for r in self.record["runs"]}),1)
        self.assertEqual(len({r["evidence"]["outputs"] for r in self.record["runs"]}),2)

    def test_previous(self):
        self.check_previous("seek","d838c5cb8173dadc1517226b863de42f89b53751746b8cf44b1c3fda743bd2e3")
        self.check_previous("gather","a962d8741fd6cc6999f8c5cfa4711b8bd84fd0b5b3581b6f31e81cf7bd4ed375")

        self.check_previous("probe","cdfdf8a9fdf6c164d2cb9fefb1c1bcbf3fbc41dda6ed41589c82517b065e7a5c")

        self.check_previous("lanes","7e0c6e385f277b1c3094aa6c0f0a0fbe63e708c8f3e9cc294114b3f7c1fd4541")
        self.check_previous("owed","2a3cce45906c0fc41e7112d765471c6cb91535eb2ddc61412b63b9e299c6c422")
        self.check_previous("radix","6618071e114c63752f4da2b66e58dfe45eaf9461d2050633b0250107528f31e8")
        self.check_previous("lex","29fdf154d31bf529cc408155a670127f24714f111398a44b42fc95e576bccecc")
        self.check_previous("bits","29ae460058e7ea323f06f0695a2becb1386265c621fba62490bf9bcc269212a0")
        self.check_previous("order","bca68f1bdee695b6d11f9da9cf57671decb755ff5786843709eb9f9e550a70f8")
        self.check_previous("edges","2181e1d68051b53570b0730dd3658d2e7ffa7125b3b702046f07888c91312eb5")
        self.check_previous("names","8fe7ad513de99de95656b074a1c3f4307f7b726dec6763e660bb21aa33868639")
        self.check_previous("tails", "5d0636cb14049cf79b57311a5068d07b94685ec6c8325252ec5fee93f220bfae")

    def check_previous(self, revision, fingerprint):
        history = w.HERE/"history"
        archived = (history/f"{revision}-workspace.json").read_bytes()
        self.assertEqual(w.sha(archived),fingerprint)
        record = json.loads(archived)
        lock = history/f"{revision}-plans.json"
        plans = json.loads(lock.read_bytes())
        work = [(p["id"],int(p["name"].split("/")[1]),profile,p["plan_sha256"])
                for p in plans["cells"] if p["name"].startswith("parallel/")
                for profile in w.PROFILES]
        with patch.object(w,"CONTROL",history/f"{revision}-development.json"), patch.object(w,"LOCK",lock), \
                patch.object(w,"cases",return_value=(None,work)):
            self.assertEqual(w.verify(record)["checks"],3272)
        with self.assertRaisesRegex(ValueError,"configuration"):
            w.verify(record)
        for a,b in zip(record["runs"],self.record["runs"],strict=True):
            self.assertEqual(a["evidence"]["link_inputs"],b["evidence"]["link_inputs"])
            old,new = a["evidence"]["oracles"],b["evidence"]["oracles"]
            for name in (() if revision in ("lanes","owed","radix","lex","bits","order","edges","names","tails") else ("lfind","lgrep")):
                self.assertNotEqual(old[name]["binary_sha256"],new[name]["binary_sha256"])
                old[name]["binary_sha256"] = new[name]["binary_sha256"]
            self.assertEqual(old,new)

    def test_scheduler(self):
        # All ready jobs must be able to enter together, even at the largest limit.
        for limit in (1,2,4,8):
            with self.subTest(limit=limit):
                barrier = Barrier(limit,timeout=10)
                nodes = {str(i):([],i) for i in range(limit)}
                nodes["join"] = (list(nodes),None)
                def run(step):
                    if step is not None:
                        barrier.wait()
                    return step
                jobs = w.schedule(nodes,limit,run)
                self.assertEqual({jobs[str(i)]["slot"] for i in range(limit)},set(range(limit)))
                self.assertEqual(list(jobs)[-1],"join")
        for limit in (0,True,3,9):
            with self.assertRaises(ValueError):
                w.schedule({},limit,lambda _:None)
        with self.assertRaisesRegex(ValueError,"dependency"):
            w.schedule({"self":(["self"],1)},1,lambda _:None)

    def test_propagate_failure(self):
        seen = []
        def fail(step):
            seen.append(step)
            raise ValueError("failed prerequisite")
        with self.assertRaisesRegex(ValueError,"failed prerequisite"):
            w.schedule({"first":([],1),"second":(["first"],2)},2,fail)
        self.assertEqual(seen,[1])

    def test_tampered_trace(self):
        for change in ("drop","case","identity","command","slot","overlap","parent","outputs",
                       "link","receipt","oracle","checks","early","peak","tools","scored"):
            with self.subTest(change=change), self.assertRaises(ValueError):
                record = deepcopy(self.record)
                row = record["runs"][0]
                jobs = row["jobs"]
                if change=="drop":
                    record["runs"].pop()
                elif change=="case":
                    row["workers"] = True
                elif change=="identity":
                    row["plan_sha256"] = "f"*64
                elif change=="command":
                    jobs["lls/check"]["command"]["argv"].append("--opt")
                elif change=="slot":
                    jobs["lgrep/compile"]["slot"] = 1
                elif change=="overlap":
                    jobs["assemble_output"]["command"]["start_ns"] = jobs["compiler_assemble"]["command"]["start_ns"]
                elif change=="parent":
                    jobs["compiler_link"]["command"]["start_ns"] = jobs["compiler_assemble"]["command"]["end_ns"]-1
                elif change=="outputs":
                    row["evidence"]["outputs"] = record["runs"][1]["evidence"]["outputs"]
                elif change=="link":
                    del row["evidence"]["link_inputs"]["build/output-x86_64.o"]
                elif change=="receipt":
                    row["evidence"]["oracles"]["lfetch"]["checks"] -= 1
                elif change=="oracle":
                    row["checks"]["lfind"]["stdout"] = row["checks"]["lls"]["stdout"]
                elif change=="checks":
                    del row["checks"]["lls"]
                elif change=="early":
                    row["checks"]["lgrep"]["start_ns"] = jobs["lgrep/compile"]["command"]["start_ns"]
                elif change=="peak":
                    row["peak"] += 1
                elif change=="tools":
                    record["tools"]["ld"]["sha256"] = "0"*64
                elif change=="scored":
                    record["scored"] = True
                del record["digest"]
                record["digest"] = w.digest(record)
                w.verify(record)
