"""Verify the placement design independently of the time estimates."""
from collections import Counter
from itertools import permutations
from pathlib import Path
import sys
from unittest import TestCase

from evaluation.contract import require
from evaluation.micro import digest, measure, padding_runs as run
from evaluation.micro import split_hints, two_fields, window_comparisons as windows
from evaluation.micro.generate import vector
from evaluation.micro.oracle import HEADER, MAGIC


def check_window(case,reply):
    magic,start,width,n,m,code = HEADER.unpack_from(case.packet)
    require(magic==MAGIC and 0<width<=n-start and n==m<=1<<20,"wrong comparison bounds")
    payload = case.packet[HEADER.size:]
    require(len(payload)==n+m,"wrong payload length")
    result = bytearray([0])
    for pos in range(start,n-width+1,(code+1)*16):
        a,b = payload[pos:pos+width],payload[n+pos:n+pos+width]
        result.append(1+(a>b)-(a<b))
    return bytes(result)==reply


class Placement(TestCase):
    def test_alignment(self):
        for start in range(256):
            slop = 48-(start&48)
            c = (64-(start&48))&48
            for base,pad in ((16,slop),(0,c)):
                self.assertEqual(pad%16,0)
                self.assertTrue(0<=pad<=48)
                self.assertEqual((base+start+pad)%64,start%16)
            for address in range(64):
                rust = ((-address)%64+c)&63
                self.assertEqual((address+rust+start)%64,start%16)

    def test_orders(self):
        self.assertEqual(len({x for pair in run.SEEDS.values() for x in pair}),24)
        for seeds in run.SEEDS.values():
            for seed in seeds:
                rows = [order for b,k,order in run.schedule(seed,["x"]) if b>=0]
                self.assertEqual(len(rows),two_fields.BLOCKS)
                positions = Counter((p,i) for row in rows for i,p in enumerate(row))
                self.assertEqual(len(positions),64)
                self.assertEqual(set(positions.values()),{30})
                neighbors = Counter(pair for row in rows for pair in zip(row,row[1:]))
                self.assertEqual(neighbors,{k:30 for k in permutations(run.PROGRAMS,2)})
                for a,b in permutations(run.PROGRAMS,2):
                    self.assertEqual(sum(row.index(a)<row.index(b) for row in rows),120)

    def test_packets(self):
        seen = set()
        original = {k:(digest(c.packet),digest(r)) for group in ("short","long")
                    for (_,k),(c,r) in split_hints.STUDIES[group].programs().items()}
        offsets = set()
        line = set()
        for name in run.SEEDS:
            group = run.cases(name)
            self.assertFalse(seen.intersection(group))
            seen.update(group)
            if name in ("low","high"):
                self.assertEqual(len(group),16 if name=="low" else 24)
                continue
            self.assertEqual(len(group),16)
            for k,(case,reply) in group.items():
                self.assertTrue(check_window(case,reply))
                if name in run.LAYOUTS:
                    self.assertEqual(original.pop(k),(digest(case.packet),digest(reply)))
                if name.startswith("line"):
                    _,start,width,n,_,_ = HEADER.unpack_from(case.packet)
                    self.assertEqual(width,279)
                    offsets.add(start)
                    raw = case.packet[HEADER.size:]
                    length = n-63
                    line.add((digest(raw[start:start+length]),digest(raw[n+start:n+start+length]),digest(reply)))
                    for pos in range(start,n-width+1,320):
                        self.assertEqual(raw[pos:pos+16],raw[n+pos:n+pos+16])
                        self.assertNotEqual(raw[pos+16:pos+24],raw[n+pos+16:n+pos+24])
        self.assertFalse(original)
        self.assertEqual(offsets,set(range(64)))
        self.assertEqual(len(line),1)
        self.assertEqual(len(seen),200)

    def test_changed_order(self):
        key,case = next(iter(run.cases("small").items()))
        seed = run.SEEDS["small"][0]
        block,_,order = next(run.schedule(seed,[key]))
        row = [block,key,[[k,{}] for k in reversed(order)]]
        with self.assertRaisesRegex(ValueError,"changed order"):
            run.pairs([row],{key:case},seed)


def preflight(folder):
    programs = run.variants.check(folder)
    count = 0
    def check(case,reply,prepared=True):
        nonlocal count
        for name in programs:
            measure.trial(folder/name/"program",case,reply,prepared)
        count += 1
    for group in split_hints.STUDIES.values():
        for item in group.programs().values():
            check(*item)
    for group in ("windows","low","high","line0","line1","line2","line3"):
        for item in run.cases(group).values():
            check(*item)
    for start in (0,1,15,16,31,32,47,48,63,64):
        for first in (-1,0,15):
            check(*windows.payload(97,16,first,23,start))
        n = (1<<20)-start
        left = bytes(1<<20)
        right = left[:-1]+b"\xff"
        check(vector("full","byte_compare",left,right,offset=start,n=n),b"\0\0")
    for a,b,n in ((b"1",b"12",1),(b"12",b"1",1),(b"",b"",0)):
        check(vector("different","byte_compare",a,b,n=n),b"\1")
    # These inputs fail before the first marker.
    check(vector("range","byte_compare",b"1",b"1",n=2),b"\1",False)
    check(vector("shape","byte_compare",bytes((1<<20)+1),b"",n=1),b"\4",False)
    print(count,"packets checked on",len(programs),"programs")


if __name__=="__main__":
    preflight(Path(sys.argv[1]).resolve())
