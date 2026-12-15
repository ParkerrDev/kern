"""Independently reproduce answers and compare row-level decisions with Wasm traces."""
from collections import deque
from copy import deepcopy
import gzip
import json
import unittest

import window_resume_report as report


def fixture(key,rows=2097155):
    """Represent each invalid value by the position of its one high bit."""
    if key not in ("gaps","couple","dense","steps","patches","salt","spray","rare","twins",
                   "mist","shower","triplets","steady","broken","quartets"):
        raise ValueError("Expected a single-bit fixture")
    flags = bytearray(rows)
    history = deque([0]*64)
    mask = 0xffffffff
    state,remaining,valid = 0x154a7,0,0
    a = b = 2166136261
    total = 0
    for i in range(rows+4):
        if i>=rows:
            value = -123456789
        else:
            state ^= state*8192 & mask
            state ^= state//131072
            state ^= state*32 & mask
            if key=="patches":
                if not remaining:
                    remaining = 257+state//262144%1024
                    valid = 1+state//268435456
                accept = valid>0
                valid -= 1
                remaining -= 1
            elif key in ("twins","triplets"):
                if not remaining:
                    valid = 2 if key=="twins" else 3
                    remaining = valid+1+state//65536%256
                accept = valid>0
                valid -= 1
                remaining -= 1
            elif key=="steady":
                accept = i%43==0
            elif key in ("broken","quartets"):
                if not remaining:
                    remaining = 5+state//65536%256
                    valid = 4
                accept = valid>0 and (key=="quartets" or valid!=2)
                valid -= 1
                remaining -= 1
            elif key=="mist":
                accept = state < (1<<27)
            elif key=="shower":
                accept = state < (1<<29)
            elif key=="spray":
                accept = state<268435456
            elif key=="rare":
                accept = state<16777216
            elif key=="salt":
                accept = state<67108864
            elif key=="steps":
                accept = i%256<8
            elif key=="dense":
                accept = i%61==0
            else:
                accept = i%509 < (2 if key=="couple" else 1)
            if accept:
                sample = state%65536
                total += sample-history.popleft()
                history.append(sample)
                value = total
            else:
                flags[i] = 16+(state//268435456)%15
                value = -1
        a = ((a^(value&mask))*16777619)&mask
        if i<rows+2:
            b = ((b^(value&mask))*16777619)&mask
            b = ((b^((value>>32)&mask))*16777619)&mask
    return (rows-flags.count(0),a,b),flags


def model(flags,width,current,sparse=False,paired=False,consecutive=False):
    """Count whole rejected runs without vector operations or tagged offsets."""
    end = len(flags)//4*4
    block = 8 if paired or consecutive else (32 if current else 64)//width
    row = misses = deadline = 0
    scans = progress = skipped = individual = 0
    empty = idle = single = pairs = three = more = runs = 0
    while row<end:
        # An equal group is all valid, or all share one invalid bit.
        if flags.count(flags[row],row,row+4)==4:
            reject = flags[row]!=0
            row += 4
            group = 32//width
            while reject and row+group<=end and flags[row] and flags.count(flags[row],row,row+group)==group:
                row += group
            misses = 0
            continue
        misses += 1
        if misses==1:
            stop = row+4
        elif misses==2 and row>=deadline:
            stop = (row//16+1)*16
        else:
            span = 2048 if row<deadline else 256
            stop = (row//span+1)*span
            deadline,misses = stop+2048,0
            scans += 1
            if paired or consecutive:
                start = row
                seen = False
                while row+block<=end:
                    accepted = flags.count(0,row,row+block)
                    if consecutive and accepted==3 and flags.find(bytes(3),row,row+block)>=0:
                        runs += 1
                        three += 1
                    elif accepted>2:
                        three += accepted==3
                        more += accepted>3
                        break
                    if not accepted:
                        if seen and row<stop:
                            idle += 1
                        else:
                            empty += 1
                    else:
                        seen = True
                        single += accepted==1
                        pairs += accepted==2
                    row += block
                if row>start:
                    stop = row+block
            elif sparse:
                start = row
                while row+block<=end:
                    accepted = flags.count(0,row,row+block)
                    if accepted>1:
                        if accepted==2:
                            pairs += 1
                            stop = row+block
                        break
                    empty += accepted==0
                    single += accepted==1
                    row += block
                if row>start:
                    stop = row+block
            else:
                limit = end if current else min(stop,end)
                first = flags.find(0,row,limit)
                count = ((limit if first<0 else first)-row)//block*block
                if count:
                    progress += 1
                    skipped += count
                    row += count
                    if current:
                        stop = row+block
        stop = min(stop,end)
        individual += stop-row
        row = stop
    if paired or consecutive:
        return [scans,empty,idle,single,pairs,runs,individual,three,more]
    if sparse:
        return [scans,empty,single,pairs,individual]
    return [scans,progress,skipped,individual]


class Resume(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs,cls.builds,cls.versions,cls.optimized,cls.elapsed = report.validate()

    def test_fixtures_and_counts(self):
        traces = report.read(report.ROOT/"trace.json")
        for key in ("gaps","couple","dense","steps","patches","salt"):
            totals,flags = fixture(key)
            self.assertEqual(totals,(report.REJECTED[key],report.HASHES["i32"][key],
                                     report.HASHES["i64"][key]))
            for word,width in report.old.WIDTHS.items():
                for name in ("Prior","Slop"):
                    self.assertEqual(model(flags,width,name=="Slop"),traces[word][key][name])

    def test_paths(self):
        paths = report.read(report.ROOT/"trace.json")
        for slot,value in ((0,0),(1,-1),(2,3),(3,report.old.ROWS+1)):
            bad = deepcopy(paths)
            bad["i64"]["steps"]["Slop"][slot] = value
            with self.assertRaises(ValueError):
                report.trace.check(bad)
        del paths["i32"]["salt"]
        with self.assertRaises(ValueError):
            report.trace.check(paths)

    def test_runs(self):
        for tag,change in (
                ("peers-reserved",lambda t:t["pages"].pop()),
                ("compiler-open",lambda t:t["pages"].append(1)),
                ("peers-open",lambda t:t["results"]["patches"].update(hash=1)),
                ("compiler-reserved",lambda t:t["results"]["salt"]["samples"]["Slop B"].pop()),
                ("blocks",lambda t:t["results"]["dense"].update(rejected=0)),
                ("stride",lambda t:t["creation"].reverse()),
                ("follow",lambda t:t["results"]["steps"].update(checkedWords=0))):
            data = deepcopy(self.runs["i32"][tag])
            change(data["engines"]["reverse"]["webkit"])
            with self.assertRaises(ValueError,msg=tag):
                report.check_run("i32",tag,data,self.builds["i32"],dict(self.versions))

    def test_code(self):
        report.check_sdk(self.builds)
        raw = json.loads(gzip.decompress((report.ROOT/"code.json.gz").read_bytes()))
        for name in ("Slop","Prior"):
            bad = deepcopy(self.builds)
            bad["i64"]["modules"][name]["sha256"] = "0"*64
            with self.assertRaises(ValueError):
                report.check_sdk(bad)
            with self.assertRaises(ValueError):
                report.check_build(bad,raw,self.optimized)
        changed = deepcopy(self.optimized)
        changed["i32"]["reserved"]["C resume"]["lines"].pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,changed)
        next(iter(raw.values())).pop()
        with self.assertRaises(ValueError):
            report.check_build(self.builds,raw,self.optimized)

    def test_listing_order(self):
        for word,tag,before,after,digest in (
                ("i32","open","47c test %r13d, %edx","47c test %edx, %r13d",
                 "633a19c895bfb6871c258722588eeb21ae93e5a227809d835cac85e0d855c278"),
                ("i64","reserved","51a test %r10d, %r11d","51a test %r11d, %r10d",
                 "f26b3e0101b77fee8edfe2e0d1dd714dee0545311e40a6edac0ccd569719cd68")):
            fresh = deepcopy(self.optimized)
            got = fresh[word][tag]["Prior"]
            i = got["lines"].index(before)
            got["lines"][i] = after
            got["digest"] = report.jsc.digest(got["lines"])
            self.assertEqual(got["digest"],digest)
            for a,b in ((self.optimized,fresh),(fresh,self.optimized)):
                report.shared.check_webkit(self.builds,a,b,"Prior")
            for wrong in (after.replace("test","and"),after.rsplit(" ",1)[0]+" %r9d","ff"+after):
                got["lines"][i] = wrong
                got["digest"] = report.jsc.digest(got["lines"])
                with self.assertRaises(ValueError):
                    report.shared.check_webkit(self.builds,self.optimized,fresh,"Prior")

    def test_counts(self):
        for scored,expected in ((True,(7360,38272)),(False,(1664,6656))):
            data = [report.shared.counts(d) for group in self.runs.values() for tag,d in group.items()
                    if (tag in report.PANELS)==scored]
            self.assertEqual(tuple(map(sum,zip(*data)))[:2],expected)
        self.assertEqual(len(list(report.comparisons(self.runs))),184)
        self.assertEqual(len(self.elapsed),104)

    def test_margins(self):
        def result(peer,gap=1,zero=False):
            # The faster standalone time for C is irrelevant to the slower group.
            windows = {"compiler":{"Slop":10,"C resume":12},"peers":{"Slop":2,"C":peer}}
            return ("open","forward",windows,gap,zero)
        def verdict(*records):
            return report.verdict(records,("C resume","C"))
        good = [result(4)]*4
        self.assertEqual(verdict(*good),"lead")
        self.assertEqual(verdict(*[result(0.25)]*4),"loss")
        self.assertEqual(verdict(*[result(2)]*4),"tie")
        self.assertEqual(verdict(*good[:3]),"uncertain")
        for last in (result(4,2),result(4,zero=True),result(2),result(0.25)):
            self.assertEqual(verdict(*good[:3],last),"uncertain")


if __name__=="__main__":
    unittest.main()
