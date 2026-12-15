"""Check the identity of the previous path and all unchanged controls."""
from copy import deepcopy
from statistics import median
import unittest

import predicate_report as p


class PredicateEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = p.previous.prior.read(p.previous.ROOT/"builds.json")
        cls.meta = p.previous.prior.read(p.ROOT/"builds.json")

    def test_published(self):
        p.previous.published()
        p.published()

    def test_reference_hashes(self):
        # Generate the inputs again with explicit 32-bit wraparound and
        # compute the answers out of place, independently of driver.js.
        ops = {"clip":lambda x:min(x,100), "lower":min, "middle":lambda x,y,z:median((x,y,z)),
               "choose":lambda x,y,m:y^((x^y)&m), "ascending":lambda x,y,z:int(x<=y<=z),
               "intensity":lambda x,y,z:(77*x+150*y+29*z+128)//256}
        rows = p.previous.r.ROWS
        mask = (1<<32)-1
        edges = [0,1,2,99,100,101,127,128,254,255]
        for name,stride in p.previous.b.KEYS.items():
            seed = 0x5a9e013f
            size = rows*stride
            data = bytearray(size+16)
            for i in range(len(data)):
                seed ^= (seed<<13)&mask
                seed ^= seed>>17
                seed ^= (seed<<5)&mask
                data[i] = edges[i%len(edges)] if i<size and i%17==0 else seed&255
            out = bytearray(ops[name](*data[i:i+stride]) for i in range(0,size,stride))
            out.extend(data[rows:])
            digest = 2166136261
            for value in out:
                digest = ((digest^value)*16777619)&mask
            self.assertEqual(digest,p.previous.HASHES[name],name)

    def test_paths(self):
        for name,key in (("Prior","ascending"),("Slop","clip"),("C SIMD","ascending")):
            meta = deepcopy(self.meta)
            meta["modules"][name]["maps"][key]["listing"] = "a"*64
            with self.assertRaises(ValueError):
                p.check_delta(meta,self.old)
        meta = deepcopy(self.meta)
        meta["modules"]["Slop"]["maps"]["ascending"] = meta["modules"]["Prior"]["maps"]["ascending"]
        with self.assertRaises(ValueError):
            p.check_delta(meta,self.old)

    def test_missing_control(self):
        data = p.previous.prior.read(p.ROOT/"second.json")
        del data["engines"]["reverse"]["node"]["results"]["ascending"]["samples"]["Prior copy"]
        with self.assertRaises(ValueError):
            p.previous.check_run(data,self.meta["modules"],{},p.study)

    def test_prior_gap(self):
        window = dict.fromkeys(p.study.NAMES,1)
        window["Prior"] = 3
        self.assertEqual(p.previous.verdict([window]*4,["Prior"],p.study),"uncertain")
        window["Prior copy"] = 3
        self.assertEqual(p.previous.verdict([window]*4,["Prior"],p.study),"lead")


if __name__=="__main__":
    unittest.main()
