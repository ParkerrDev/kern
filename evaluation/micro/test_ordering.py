"""Challenge the stability oracle, pinned protocol and timing summaries."""
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
from struct import iter_unpack
from tempfile import TemporaryDirectory
import unittest

from evaluation.micro import check_tables, compare, ordering as study


class Ordering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record,cls.summary = study.replay()

    def test_archive(self):
        previous,table = study.replay(revision="radix")
        dimensions = {n:dict(distribution=n,records=131072,input_bytes=1048576) for n in study.CASES}
        check_tables.check_rows(compare.BENCH/"radix-sort.csv",table,dimensions)
        for key in ("fixtures","seed","blocks","warmups","programs","modes","records"):
            self.assertEqual(previous["plan"][key],self.record["plan"][key])
        for mode in study.MODES:
            old,new = previous["images"][mode],self.record["images"][mode]
            self.assertEqual(new["Previous"],old["Kern"])
            for peer in ("Rust","GCC","Clang"):
                self.assertEqual(old[peer],new[peer])
        with self.assertRaises(ValueError):
            study.validate(previous)

    def test_patterns(self):
        sizes = [131072,4096,2,1,131072,131072,32768]
        digits = [4,2,4,0,4,4,4]
        for case,distinct,width in zip(study.CASES,sizes,digits,strict=True):
            item,out,meta = study.request(case)
            rows = list(iter_unpack("<II",item.packet[48:]))
            keys = [k for k,_ in rows]
            ordered = sorted(keys)
            self.assertEqual((meta["distinct"],meta["varying"]),(distinct,width))
            self.assertEqual(len(rows),131072)
            self.assertEqual(len(set(keys)),distinct)
            self.assertEqual(set(Counter(keys).values()),{131072//distinct})
            self.assertEqual(len({t for _,t in rows}),131072)
            self.assertEqual(keys==ordered,case in ("ascending","equal"))
            self.assertEqual(keys==ordered[::-1],case in ("descending","reverse_ties","equal"))
            self.assertEqual(out[0],0)
            self.assertEqual(list(iter_unpack("<II",out[1:])),sorted(rows,key=lambda x:x[0]))
            if case=="reverse_ties":
                self.assertNotEqual(out[1:33],b"".join(item.packet[-8*i:len(item.packet)-8*(i-1)]
                                                       for i in range(1,5)))

    def test_coverage(self):
        self.assertIs(self.summary["scored"],False)
        self.assertNotIn("aggregate",self.summary)
        self.assertEqual(self.summary["family_size"],56)
        self.assertEqual(len(self.record["rows"]),462)
        self.assertEqual(sum(len(r["trials"]) for r in self.record["rows"]),2310)
        for d in self.summary["cells"].values():
            self.assertEqual((d["candidate"]["n"],d["baseline"]["n"]),(30,30))

    def test_substitution(self):
        record = deepcopy(self.record)
        warm,last = record["rows"][0],record["rows"][-1]
        for node,key,value in (
            (record["plan"],"scored",True),(record["plan"],"records",0),
            (record["plan"]["fixtures"]["reverse_ties"],"distinct",1),
            (record["plan"]["sources"],"ordering.py","0"*64),
            (record["images"]["prepared"]["Previous"],"bytes",0),
            (warm,"block",False),(warm["trials"][0],"output","0"*64),
            (last,"case","other"),(last,"trials",last["trials"][::-1]),
            (last["trials"][0],"exit",1),(last["trials"][0],"wall_ns",True),
            (record,"rows",record["rows"][1:])):
            with self.subTest(field=key):
                old,node[key] = node[key],value
                with self.assertRaises(ValueError):
                    study.validate(record)
                node[key] = old

    def test_stale_summary(self):
        with TemporaryDirectory() as folder:
            data = deepcopy(self.record)
            data["rows"][-1]["trials"][0]["wall_ns"] += 1
            (Path(folder)/study.RAW).write_bytes(gzip.compress(json.dumps(data).encode()))
            (Path(folder)/study.SUMMARY).write_bytes((compare.BENCH/study.SUMMARY).read_bytes())
            with self.assertRaisesRegex(ValueError,"stale ordering"):
                study.replay(Path(folder))
