"""Check unchanged packets and the distribution at either side of a line split."""
from collections import Counter
import json
from unittest import TestCase

from evaluation.micro import ROOT, digest, split_hints as plan
from evaluation.micro.oracle import HEADER, MAGIC


class SplitInputs(TestCase):
    def test_earlier_packets(self):
        prior = ROOT/"history/lookahead"
        seen = set()
        for name in ("early","near","far","stride","sweep"):
            expected = json.loads((prior/(name+".json")).read_bytes())["inputs"]["cases"]
            cases = plan.STUDIES[name].programs()
            self.assertEqual(expected,{k:[digest(v.packet),digest(r)] for (_,k),(v,r) in cases.items()})
            self.assertFalse(seen.intersection(expected))
            seen.update(expected)
        self.assertEqual(len(seen),216)
        self.assertEqual(digest(plan.PATCH.read_bytes()),
                         "2b2334434b90f48d336eefe4bbec1bda0c1173a9b3a879d90d7196d98c3b3d35")
        self.assertEqual(len({s for pair in plan.SEEDS.values() for s in pair}),14)

    def test_fresh_packets(self):
        cases = plan.fresh(plan.LAYOUTS)
        self.assertEqual(len(cases),64)
        for w,step in ((153,192),(283,320),(451,512),(937,1152)):
            count = ((1<<20)-33)//step//192*192
            length = count*step+33
            self.assertLessEqual(length,1<<20)
            for late in range(4):
                ref = None
                for start in (24,25,32,33):
                    label = f"{w}-late{late}-{start}"
                    case,reply = cases["prepared",label]
                    self.assertEqual(HEADER.unpack_from(case.packet),
                                     (MAGIC,start,w,length,length,step//16-1))
                    self.assertEqual(len(case.packet),HEADER.size+2*length)
                    raw = case.packet[HEADER.size:]
                    stop = start+count*step
                    pair = raw[start:stop],raw[length+start:length+stop]
                    if ref is None:
                        ref = pair
                    self.assertEqual(ref,pair)
                    self.assertEqual(len(range(start,length-w+1,step)),count)
                    self.assertEqual(reply[:1],b"\x00")
                    self.assertEqual(len(reply),count+1)
                    self.check_order(*pair,w,step,late,reply[1:])

    def check_order(self,left,right,width,step,late,answers):
        tally = Counter()
        for i,value in enumerate(answers):
            k = i*step
            x,y = left[k:k+width],right[k:k+width]
            lane = next(j for j in range(width) if x[j]!=y[j])
            self.assertLess(lane,24)
            self.assertEqual(value,2 if x>y else 0)
            self.assertNotEqual(x>y,x[lane+1]>y[lane+1])
            tally[lane,value] += 1
        for j in range(24):
            for sign in (0,2):
                weight = 2*(3-late) if j<16 else 4*late
                self.assertEqual(tally[j,sign],len(answers)//192*weight)
