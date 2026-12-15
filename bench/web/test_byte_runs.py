"""Reject incomplete or substituted byte evidence even with a fresh manifest."""
from copy import deepcopy
import unittest

import byte_report as p


class ByteEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta,cls.code = p.prior.read_archive(p.ROOT,p.FILES,p.b.COMPILED,False)
        cls.trial = p.prior.read(p.ROOT/"first.json")

    def test_unchanged(self):
        p.published()

    def test_substituted_binary(self):
        for key in ("Slop","Scalar","Copy","Scalar copy","C copy","Reset"):
            meta = deepcopy(self.meta)
            meta["modules"][key]["sha256"] = "a"*64
            with self.assertRaises(ValueError):
                p.check_build(meta,self.code)

    def test_substituted_code(self):
        code = deepcopy(self.code)
        next(iter(code.values())).pop()
        with self.assertRaises(ValueError):
            p.check_build(self.meta,code)

    def test_samples(self):
        for field in ("hash","checkedBytes","missing","negative","nonfinite","control","order","base"):
            data = deepcopy(self.trial)
            row = data["engines"]["forward"]["node"]["results"]["ascending"]
            if field in ("hash","checkedBytes"):
                row[field] += 1
            elif field=="missing":
                row["samples"]["C SIMD"].pop()
            elif field=="control":
                del row["samples"]["C copy"]
            elif field=="order":
                data["orders"]["reverse"][0].reverse()
            elif field=="base":
                data["modules"]["Slop"]["base"] += 1
            else:
                row["samples"]["Slop"][0] = float("nan") if field=="nonfinite" else -1
            with self.assertRaises(ValueError):
                p.check_run(data,self.meta["modules"],{})

    def test_noise(self):
        sample = {"Slop":3,"Scalar":6,"C SIMD":4,"Copy":3,"C copy":4,"Scalar copy":6}
        peers = ["C SIMD"]
        self.assertEqual(p.verdict([sample]*4,peers),"lead")
        for name in p.b.COPIES:
            self.assertEqual(p.verdict([sample]*3+[{**sample,name:sample[name]+1}],peers),"uncertain")
        for when,want in ((2,"loss"),(3,"tie")):
            other = {**sample,"C SIMD":when,"C copy":when}
            self.assertEqual(p.verdict([other]*4,peers),want)
            self.assertEqual(p.verdict([sample]*3+[other],peers),"uncertain")


if __name__=="__main__":
    unittest.main()
