"""Independent check of the records, comparison order and launch balance."""
from collections import Counter
from itertools import permutations
import unittest

from evaluation.micro import line_sweep, two_fields
from evaluation.micro.oracle import HEADER, MAGIC


class Sweep(unittest.TestCase):
    def test_records(self):
        cases = line_sweep.programs()
        self.assertEqual(len(cases),64)
        reference = None
        for start in range(64):
            v,reply = cases["prepared",f"557-sweep-{start}"]
            magic,pos,width,a,b,code = HEADER.unpack_from(v.packet)
            self.assertEqual((magic,pos,width,a,b,code),(MAGIC,start,557,1044543,1044543,39))
            data = v.packet[HEADER.size:]
            self.assertEqual(len(data),a+b)
            pair = data[pos:pos+1044480],data[a+pos:a+pos+1044480]
            if reference is None:
                reference = pair
            self.assertEqual(pair,reference)
            lanes = Counter()
            result = bytearray([0])
            for off in range(pos,a-width+1,16*(code+1)):
                x,y = data[off:off+width],data[a+off:a+off+width]
                first = next(j for j in range(width) if x[j]!=y[j])
                self.assertLess(first,24)
                self.assertNotEqual(x[first+1],y[first+1])
                self.assertNotEqual(x[first+1]>y[first+1],x>y)
                lanes[first,x>y] += 1
                result.append(1+(x>y)-(x<y))
            self.assertEqual(len(result),1633)
            self.assertEqual(result,reply)
            self.assertEqual(len(lanes),48)
            self.assertEqual(set(lanes.values()),{34})

    def test_schedule(self):
        cases = {("prepared",str(i)):None for i in range(64)}
        self.assertEqual(len(set(line_sweep.SEEDS)),2)
        for seed in line_sweep.SEEDS:
            orders = {case:Counter() for case in cases}
            runs = Counter()
            for block,mode,key,order in two_fields.plan(seed,cases):
                runs[block,mode,key] += 1
                if block>=0:
                    orders[mode,key][order] += 1
            self.assertEqual(len(runs),245*64)
            self.assertEqual(set(runs.values()),{1})
            expected = Counter({order:2 for order in permutations(two_fields.NAMES)})
            for actual in orders.values():
                self.assertEqual(actual,expected)
