"""Check the controlled first position, answer and reproducible trial plan."""
from collections import Counter
from itertools import permutations
import unittest

from evaluation.micro import byte_prefix as study
from evaluation.micro.oracle import HEADER


class PrefixComparison(unittest.TestCase):
    def test_positions(self):
        cases = study.cases()
        self.assertEqual(len(cases), 4*len(study.CASES))
        self.check_positions(cases)

    def test_long_answers(self):
        cases = study.cases(window=True)
        self.assertEqual(len(cases),2*len(study.LONG_CASES))
        self.assertTrue(set(study.SEEDS).isdisjoint(study.LONG_SEEDS))
        self.assertEqual(study.cases()["prepared","byte_scan-8192-128"],
                         cases["prepared","byte_scan-8192-128"])
        self.check_positions(cases)

    def check_positions(self,cases):
        for mode, label in cases:
            v, reply = cases[mode,label]
            op,size,pos = label.split("-")
            _,offset,n,left,right,needle = HEADER.unpack_from(v.packet)
            self.assertEqual((op,int(size)),(v.operation,n))
            a = v.packet[HEADER.size:HEADER.size+left][offset:]
            b = v.packet[HEADER.size+left:][offset:]
            self.assertEqual((len(a),len(b)),(n,n if right else 0))
            if op=="byte_scan":
                where = next((i for i,x in enumerate(a) if x==needle),n)
                result = where
            else:
                where = next((i for i in range(n) if a[i]!=b[i]),n)
                result = 0 if where==n else 1 if a[where]>b[where] else -1
            self.assertEqual(where,int(pos))
            self.assertEqual(reply,b"\0"+result.to_bytes(8,"little",signed=True))

    def test_balance(self):
        cases = study.cases()
        for seed in study.SEEDS:
            orders = {key:Counter() for key in cases}
            for block,mode,label,order in study.trials.plan(seed,cases):
                if block>=0:
                    orders[mode,label][order]+=1
            expected = Counter({p:2 for p in permutations(study.trials.NAMES)})
            for counts in orders.values():
                self.assertEqual(counts,expected)


class HelperComparison(unittest.TestCase):
    def test_swapped_pairs_include_warmup_checks(self):
        from evaluation.micro import prefix_batches as batch
        row = (5,13,8192,79,10,4,0,1,2,0)
        plan = [(-1,"cmp4/8192/79",row),(0,"cmp4/8192/79",row)]
        samples = b"0 1 12\n0 2 7\n0 0 11\n1 1 8\n1 2 16\n1 0 12\n"
        results = batch.pairs(samples,plan,"swapped")["cmp4"]
        self.assertEqual(results["cmp4/8192/79/Previous"],[
            dict(block="0",first="candidate",candidate=2,baseline=3,candidate_ok=True,baseline_ok=True)])
        self.assertEqual(results["cmp4/8192/79/libc"][0]["baseline"],4)
        for bad in (samples[7:],samples+b"2 1 20\n",samples.replace(b"2 7",b"2 0"),
                    samples.replace(b"1 0 12",b"1 1 12")):
            with self.assertRaises(ValueError):
                batch.pairs(bad,plan,"swapped")

    def test_search_window(self):
        from evaluation.micro import prefix_batches as batch
        original = batch.grid()
        expanded = batch.grid(window=True)
        self.assertEqual(len(expanded),3466)
        self.assertTrue(original.items()<=expanded.items())
        for p in range(2032,2049):
            self.assertEqual(expanded[f"window2/8192/{p}"],(8192,p,11,2))
        self.assertEqual(expanded["windowcs/8191/257"],(8191,257,12,1))
        self.assertEqual(expanded["windownull/131072/131072"],(131072,131072,8,1))
        self.assertNotIn("window2048/131072/131072",expanded)
        chosen = Counter()
        for block,key,row in batch.schedule("swapped",1,window=True):
            if block>=0 and key=="window3/8249/2047":
                chosen[row[7:]]+=1
        self.assertEqual(chosen,Counter({order:10 for order in permutations(range(3))}))

    def test_grid(self):
        from evaluation.micro import prefix_batches as batch
        grid = batch.grid()
        self.assertEqual(len(grid),2176)
        self.assertEqual(grid["edgecmp2048/8241/128"],(8241,128,10,2048))
        self.assertEqual(grid["edgehot/259/25"],(259,25,4,128))
        self.assertEqual(grid["sc8/8191/87"],(8191,87,13,8))
