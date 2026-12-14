"""Check the additional comparison workload and its timing controls."""
from collections import Counter
from itertools import permutations, product
import unittest

from evaluation.micro import two_fields as f
from evaluation.micro.oracle import HEADER


class TwoFields(unittest.TestCase):
    def test_orders(self):
        for seed in f.SEEDS:
            for case in (("process",4096),("prepared",8191)):
                rows = list(f.plan(seed,[case]))
                self.assertEqual(len(rows),f.BLOCKS+f.WARM)
                self.assertEqual(Counter(row[3] for row in rows if row[0]>=0),
                                 Counter({p:2 for p in permutations(f.NAMES)}))

    def test_independent_fields(self):
        answers = set()
        for a,b in product((-1,0,1),repeat=2):
            v,reply = f.payload(37,a,b,11,1)
            raw = v.packet[HEADER.size:]
            left,right = raw[:86],raw[86:]
            def sign(index):
                x,y = left[index],right[index]
                return (x>y)-(x<y)
            self.assertEqual((sign(slice(11,48)),sign(slice(48,None))),(a,b))
            self.assertEqual(int.from_bytes(reply[1:],"little",signed=True),3*a+b)
            answers.add(reply)
        self.assertEqual(len(answers),9)

    def test_replay_checks_warmups(self):
        cases = {("process",4096):f.payload(4096)}
        seed = f.SEEDS[0]
        receipt = dict(output=f.digest(cases["process",4096][1]),exit=0,wall_ns=10)
        rows = [[i,m,w,[[n,receipt.copy()] for n in order]]
                for i,m,w,order in f.plan(seed,cases)]
        self.assertEqual(len(f.pairs(rows,cases,seed)),4)
        with self.assertRaises(ValueError):
            f.pairs(rows[:-1],cases,seed)
        rows[0][-1].reverse()
        with self.assertRaises(ValueError):
            f.pairs(rows,cases,seed)
        rows[0][-1].reverse()
        for field,value in (("output",""),("exit",1),("wall_ns",0)):
            rows[0][-1][0][1] = {**receipt,field:value}
            with self.assertRaises(ValueError):
                f.pairs(rows,cases,seed)

    def test_interval_and_order_agreement(self):
        fast = dict(high=.98,low=.89,order=[.9,.95])
        slow = dict(high=1.2,low=1.1,order=[1.1,1.2])
        self.assertEqual(f.verdict([fast,fast]),"faster")
        self.assertEqual(f.verdict([slow,slow]),"slower")
        for r in (slow,dict(fast,high=1),dict(fast,order=[.9,1.01])):
            self.assertEqual(f.verdict([fast,r]),"open")
