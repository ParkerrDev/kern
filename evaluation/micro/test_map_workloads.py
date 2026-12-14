"""Audit workload shapes, replayed executions and simultaneous intervals."""
from collections import Counter
from copy import deepcopy
import gzip
import json
from pathlib import Path
from struct import iter_unpack
from tempfile import TemporaryDirectory
import unittest

from evaluation.micro import check_tables, compare, map_workloads as maps


class MapWorkloads(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record,cls.summary = maps.replay()

    def test_archived(self):
        latest = self.record
        for revision in ("radix","lanes","probe","gather"):
            with self.subTest(revision=revision):
                latest = self.check_previous(revision,latest)

    def check_previous(self,revision,latest):
        previous,summary = maps.replay(revision=revision)
        dimensions = {case:dict(distribution=case,records=65536,input_bytes=1048576)
                      for case in maps.CASES}
        check_tables.check_rows(compare.BENCH/f"{revision}-queries.csv",summary,dimensions)
        for key in ("fixtures","seed","blocks","warmups","programs","modes","records"):
            self.assertEqual(previous["plan"][key],self.record["plan"][key])
        for mode in maps.MODES:
            old,new = previous["images"][mode],latest["images"][mode]
            self.assertEqual(new["Previous"],old["Kern"])
            for peer in ("Rust","GCC","Clang"):
                self.assertEqual(old[peer],new[peer])
        with self.assertRaises(ValueError):
            maps.validate(previous)
        return previous

    def test_population(self):
        reference = None
        for case in maps.CASES:
            item,out,meta = maps.request(case)
            rows = list(iter_unpack("<IIII",item.packet[48:]))
            self.assertEqual((len(rows),len(out)),(65536,131072*5+1))
            counts = Counter(r[0] for r in rows)
            self.assertEqual(set(counts.values()),{16 if case=="updates" else 1})
            homes = Counter(k%131072 for k in counts)
            self.assertEqual(set(homes.values()),{16 if case=="clusters" else 1})
            self.assertEqual((meta["homes"],meta["distinct"]),(len(homes),len(counts)))
            queries = [q for r in rows for q in r[2:]]
            self.assertTrue(all(q%131072 in homes for q in queries))
            self.assertEqual(sum(q in counts for q in queries),meta["hits"])
            self.assertEqual(meta["hits"],{"hits":131072,"misses":0}.get(case,65536))
            layout = [(k,v,a%2**31,b%2**31) for k,v,a,b in rows]
            if case=="hits":
                reference = layout
                replies = list(iter_unpack("<BI",out[1:]))
                self.assertIn((1,0),replies)
                self.assertIn((1,2**32-1),replies)
            if case in ("mixed","misses"):
                self.assertEqual(layout,reference)

    def test_pairing(self):
        self.assertIs(self.summary["scored"],False)
        self.assertNotIn("aggregate",self.summary)
        self.assertEqual(self.summary["family_size"],40)
        self.assertEqual(len(self.record["rows"]),330)
        for mode in maps.MODES:
            for case in maps.CASES:
                for peer in maps.PROGRAMS[1:]:
                    d = self.summary["cells"][f"{mode}/{case}/{peer}"]
                    self.assertEqual((d["candidate"]["n"],d["baseline"]["n"]),(30,30))

    def test_substitution(self):
        record = deepcopy(self.record)
        warm,last = record["rows"][0],record["rows"][-1]
        for node,key,value in (
            (record["plan"],"scored",True),(record["plan"],"records",65535),
            (record["plan"]["fixtures"]["updates"],"hits",0),
            (record["images"]["prepared"]["Previous"],"bytes",0),
            (warm,"block",False),(warm["trials"][0],"output","0"*64),
            (last,"case",warm["case"]+"x"),(last,"trials",last["trials"][::-1]),
            (last["trials"][0],"exit",1),(last["trials"][0],"wall_ns",True),
            (record,"rows",record["rows"][1:])):
            old = node[key]
            with self.subTest(field=key), self.assertRaises(ValueError):
                node[key] = value
                maps.validate(record)
            node[key] = old

    def test_stale_summary(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            raw = (compare.BENCH/maps.RAW).read_bytes()
            data = json.loads(gzip.decompress(raw))
            data["rows"][-1]["trials"][0]["wall_ns"] += 1
            (folder/maps.RAW).write_bytes(gzip.compress(json.dumps(data).encode()))
            (folder/maps.SUMMARY).write_bytes((compare.BENCH/maps.SUMMARY).read_bytes())
            with self.assertRaisesRegex(ValueError,"stale map"):
                maps.replay(folder)
