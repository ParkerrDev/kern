"""Check rolling sums independently and exercise schedule and code validation."""
from collections import deque
from copy import deepcopy
import gzip
import json
import unittest

import window_order_report as report
from window_order_report import b,old,ROOT


def answers(rows):
    # The all-rejected patterns have the same result. Gaps accepts one
    # low word per 509 rows and uses a FIFO instead of the circular array.
    history = deque()
    mask = (1<<32)-1
    state = 0x154a7
    rejected = total = 0
    a = c = 2166136261
    for i in range(rows+4):
        if i>=rows:
            result = -123456789
        else:
            state ^= state*8192 & mask
            state ^= state//131072
            state ^= state*32 & mask
            x = (1 << (16+(state//(1<<28))%15)) if i%509 else state%65536
            if x>65535:
                result = -1
                rejected += 1
            else:
                if len(history)==64:
                    total -= history.popleft()
                history.append(x)
                total += x
                result = total
        a = ((a^(result&mask))*16777619)&mask
        if i<rows+2:
            c = ((c^(result&mask))*16777619)&mask
            c = ((c^((result>>32)&mask))*16777619)&mask
    return rejected,a,c


class Order(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,cls.versions,cls.optimized,cls.elapsed = report.validate()

    def test_outputs(self):
        self.assertEqual(answers(old.ROWS),(report.REJECTED["gaps"],report.HASHES["i32"]["gaps"],
                                            report.HASHES["i64"]["gaps"]))
        for key in ("rotate","mixedHigh"):
            self.assertEqual(report.REJECTED[key],old.ROWS)
            for word in old.WIDTHS:
                self.assertEqual(report.HASHES[word][key],report.HASHES[word]["invalid"])

    def test_runs(self):
        for tag,change in (
                ("held",lambda t:t["pages"].pop()),
                ("early",lambda t:t["pages"].append(1)),
                ("peers-reserved",lambda t:t["pages"].__setitem__(0,2)),
                ("peers-open",lambda t:t["results"]["gaps"].update(hash=1)),
                ("compiler-open",lambda t:t["creation"].reverse()),
                ("compiler-reserved",lambda t:t["results"]["rotate"]["samples"]["Vector B"].pop()),
                ("deep",lambda t:t["results"]["mixedHigh"].update(rejected=0)),
                ("reuse",lambda t:t["results"]["valid"].update(checkedWords=0))):
            data = deepcopy(self.runs["i64"][tag])
            change(data["engines"]["reverse"]["webkit"])
            with self.assertRaises(ValueError,msg=tag):
                report.check_run("i64",tag,data,self.builds["i64"],dict(self.versions))

    def test_code(self):
        report.check_sdk(self.builds)
        raw = json.loads(gzip.decompress((ROOT/"code.json.gz").read_bytes()))
        altered = deepcopy(self.builds)
        altered["i32"]["modules"]["Vector"]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            report.check_sdk(altered)
        with self.assertRaises(ValueError):
            report.check_build(altered,raw,self.optimized)
        changed = deepcopy(self.optimized)
        changed["i64"]["reserved"]["C lanes"]["lines"].pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,changed)
        next(iter(raw.values())).pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,self.optimized)

    def test_listing_order(self):
        fresh = deepcopy(self.optimized)
        got = fresh["i32"]["open"]["Vector"]
        i = got["lines"].index("47c test %r13d, %edx")
        for insn in ("test %edx, %r13d","and %edx, %r13d","test %ecx, %r13d"):
            got["lines"][i] = "47c "+insn
            got["digest"] = report.jsc.digest(got["lines"])
            if insn=="test %edx, %r13d":
                report.check_webkit(self.builds,self.optimized,fresh)
            else:
                with self.assertRaises(ValueError):
                    report.check_webkit(self.builds,self.optimized,fresh)

    def test_counts(self):
        for scored,expected in ((True,(5760,29952)),(False,(2208,9984))):
            data = [report.counts(d) for g in self.runs.values() for tag,d in g.items()
                    if (tag in report.PANELS)==scored]
            self.assertEqual(tuple(map(sum,zip(*data)))[:2],expected)
        self.assertEqual(len(list(report.comparisons(self.runs))),144)
        self.assertEqual(len(self.elapsed),144)
        for panel in b.PANELS.values():
            self.assertEqual(sum(1 if n in b.PEERS else 2 for n in panel),8)

    def test_control_gap(self):
        def result(value,gap=1,zero=False):
            return ("open","forward",{"peers":{"Vector":value,"C":8,"Zig":9}},gap,zero)
        def verdict(*records):
            return report.verdict(records,("C","Zig"))
        good = [result(5)]*4
        self.assertEqual(verdict(*good),"lead")
        self.assertEqual(verdict(*[result(11)]*4),"loss")
        self.assertEqual(verdict(*[result(8)]*4),"tie")
        self.assertEqual(verdict(*good[:3]),"uncertain")
        for last in (result(5,3),result(5,zero=True),result(8),result(11)):
            self.assertEqual(verdict(*good[:3],last),"uncertain")


if __name__=="__main__":
    unittest.main()
