"""Reject missing evidence or a change to the input and output checks."""
from copy import deepcopy
import unittest

import point_report as q


class PointStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.builds,cls.trials,_ = q.validate()

    def test_text(self):
        q.published()

    def test_sessions(self):
        for study,group in self.trials.items():
            modules = self.builds[study]["modules"]
            for edit in ("copy","zero","guard","hash","order","rows","version"):
                trial = deepcopy(group[-1])
                data = trial["engines"]["reverse"]["firefox"]["results"]["xyzw64"]
                if edit=="copy":
                    data["samples"]["C copy"].pop()
                elif edit=="zero":
                    data["samples"]["C SIMD"][0] = 0
                elif edit=="guard":
                    data["checkedBytes"] -= 16
                elif edit=="hash":
                    data["hash"] ^= 1
                elif edit=="order":
                    trial["orders"]["forward"][0].reverse()
                elif edit=="rows":
                    trial["rows"] -= 1
                else:
                    trial["engines"]["forward"]["firefox"]["version"] = "other"
                with self.assertRaises(ValueError):
                    q.check_run(trial,study,modules,{})

    def test_compiler(self):
        for study,name,key in (("layouts","Transpose","xyz32"),("layouts","Gather","xyzw64"),
                               ("compiled","Prior","xyz64"),("compiled","Slop","xyzw32"),
                               ("compiled","C SIMD","xyz32")):
            builds = deepcopy(self.builds)
            builds[study]["modules"][name]["maps"][key]["listing"] = "b"*64
            with self.assertRaises(ValueError):
                q.check_paths(builds["layouts"],builds["compiled"],q.footprint.verify()[1])

    def test_relocation(self):
        def listing(address,op):
            lines = ["0 REX.W movq r10,"+address,"a "+op]
            digest = q.sha256(("\n".join(lines)+"\n").encode()).hexdigest()
            fn = dict(listing=digest,instructions=15)
            return q.normalize({"modules":{"Rust":{"maps":{"xyz32":fn}}}},{digest:lines})
        op = "vandps xmm2,xmm1,[r10]"
        self.assertEqual(listing("0x550000001110",op),listing("0x550000031110",op))
        self.assertNotEqual(listing("0x550000001110",op),listing("0x550000001110",op.replace("xmm1","xmm4")))
        for address,read in (("0x550000001130",op),("0x550000001110","vxorps xmm2,xmm1,[r10]")):
            with self.assertRaises(ValueError):
                listing(address,read)


if __name__=="__main__":
    unittest.main()
