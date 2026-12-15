"""Decode the fixed records and verify balance independently of the generator."""
from collections import Counter
from itertools import permutations
import unittest

from evaluation.micro import stride_lines as study, two_fields
from evaluation.micro.oracle import HEADER, MAGIC


class StrideLines(unittest.TestCase):
    def test_packets(self):
        cases = study.programs()
        self.assertEqual(len(cases),32)
        for index,width in enumerate((143,246,341,460,599,694,849,981)):
            reference = None
            for residue in (0,16,32,48):
                item,reply = cases["prepared",f"{width}-stride-{residue}"]
                magic,start,n,a,b,code = HEADER.unpack_from(item.packet)
                self.assertEqual((magic,start,n,a),(MAGIC,(7+13*index)%64,width,b))
                self.assertLessEqual(a,1<<20)
                step = 16*(code+1)
                self.assertEqual(step,64*((width+63)//64)+residue)
                raw = item.packet[HEADER.size:]
                self.assertEqual(len(raw),a+b)
                left,right = raw[:a],raw[a:]
                blocks = []
                expect = bytearray([0])
                lanes = Counter()
                for j,pos in enumerate(range(start,a-width+1,step)):
                    x,y = left[pos:pos+n],right[pos:pos+n]
                    lane = next(i for i,(s,t) in enumerate(zip(x,y)) if s!=t)
                    self.assertLess(lane,24)
                    self.assertLess((x[lane]-y[lane])*(x[lane+1]-y[lane+1]),0)
                    self.assertEqual(x[lane+2:],y[lane+2:])
                    expect.append(1+(x>y)-(x<y))
                    lanes[j%4,lane,expect[-1]] += 1
                    blocks.append((x,y))
                self.assertEqual(pos+width,a)
                self.assertGreaterEqual(len(blocks),384)
                self.assertEqual(reply,expect)
                self.assertEqual(len(lanes),192)
                self.assertEqual(set(lanes.values()),{len(blocks)//192})
                if reference is None:
                    reference = blocks
                self.assertEqual(blocks,reference)

    def test_balance(self):
        self.assertEqual(len(set(study.SEEDS)),2)
        cases = {("prepared",str(i)):None for i in range(32)}
        target = Counter({order:2 for order in permutations(two_fields.NAMES)})
        for seed in study.SEEDS:
            counts = {k:Counter() for k in cases}
            for block,mode,key,order in two_fields.plan(seed,cases):
                if block>=0:
                    counts[mode,key][order] += 1
            for actual in counts.values():
                self.assertEqual(actual,target)
