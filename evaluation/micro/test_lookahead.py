"""Independently decode the comparison records and audit the launch orders."""
from collections import Counter
from itertools import permutations
import json
import unittest

from evaluation.micro import digest, lookahead as plan, pair_replay, two_fields
from evaluation.micro.oracle import HEADER, MAGIC


class Lookahead(unittest.TestCase):
    def test_previous_inputs(self):
        prior = pair_replay.PREFIX_HINTS
        covered = set()
        for name,groups in (("early",("offsets","switches")),("sweep",("sweep",)),("stride",("stride",))):
            saved = {}
            for group in groups:
                saved.update(json.loads((prior/(group+".json")).read_bytes())["inputs"]["cases"])
            for (_,key),(case,reply) in plan.STUDIES[name].programs().items():
                self.assertNotIn(key,covered)
                self.assertEqual(saved[key],[digest(case.packet),digest(reply)])
                covered.add(key)
        self.assertEqual(len(covered),120)
        self.assertEqual(covered,json.loads((prior/"traces.json").read_bytes())["rows"].keys())

    def test_records(self):
        for name,center,count in (("near",1024,960),("far",2048,384)):
            cases = plan.STUDIES[name].programs()
            self.assertEqual(len(cases),48)
            for width in (151,437,701,989):
                reference = None
                for start in (5,27,41):
                    for step in (center-16,center,center+16,center+64):
                        key = f"{width}-step-{step}-{start}"
                        case,reply = cases["prepared",key]
                        header = HEADER.unpack_from(case.packet)
                        length = start+(count-1)*step+width
                        self.assertEqual(header,(MAGIC,start,width,length,length,step//16-1))
                        self.assertLessEqual(length,1<<20)
                        data = case.packet[HEADER.size:]
                        self.assertEqual(len(data),length*2)
                        expect = bytearray([0])
                        rows = []
                        lanes = Counter()
                        for j in range(count):
                            i = start+j*step
                            x,y = data[i:i+width],data[length+i:length+i+width]
                            pos = next(p for p in range(width) if x[p]!=y[p])
                            self.assertLess(pos,24)
                            self.assertNotEqual(x[pos]<y[pos],x[pos+1]<y[pos+1])
                            self.assertNotEqual(x[pos+1],y[pos+1])
                            lanes[j%4,pos,x<y] += 1
                            rows.append((x,y))
                            expect.append(0 if x<y else 2)
                        self.assertEqual(len(lanes),192)
                        self.assertEqual(set(lanes.values()),{count//192})
                        self.assertEqual(expect,reply)
                        if reference is None:
                            reference = rows
                        self.assertEqual(reference,rows)

    def test_protocol(self):
        doc = (pair_replay.ROOT/"lookahead.md").read_text()
        self.assertEqual(plan.IMAGES.keys(),set(two_fields.NAMES))
        for sha in plan.IMAGES.values():
            self.assertIn(sha,doc)
        target = Counter({order:2 for order in permutations(two_fields.NAMES)})
        seeds = set()
        for study in plan.STUDIES.values():
            cases = study.programs()
            for seed in study.SEEDS:
                self.assertIn(str(seed),doc)
                counts = {k:Counter() for k in cases}
                for block,mode,key,order in two_fields.plan(seed,cases):
                    if block>=0:
                        counts[mode,key][order] += 1
                for row in counts.values():
                    self.assertEqual(row,target)
                seeds.add(seed)
        self.assertEqual(len(seeds),10)
