"""Exercise archived measurements and ensure phase and layout errors fail closed."""
from copy import deepcopy
import gzip
import json
import unittest

import refill_report as r


class Refills(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trials,cls.builds,_ = r.validate()
        cls.original = r.read(r.cost.ARCHIVE/"compiled-builds.json")

    def test_tables(self):
        r.published()

    def test_phases(self):
        for issue in ("negative","missing","late","infinite","all","zero"):
            trial = deepcopy(self.trials["split"][0])
            row = trial["engines"]["reverse"]["chromium"]["results"][r.KEY]
            copies = row["copies"]["AssemblyScript"]
            total = row["samples"]["AssemblyScript"][0]
            if issue=="missing":
                copies.pop()
            elif issue=="all":
                del row["copies"]["C copy"]
            else:
                copies[0] = {"negative":-1,"late":total+1,"infinite":float("inf"),"zero":0}[issue]
            with self.assertRaises(ValueError):
                r.check_run("split",trial,self.original,{})

    def test_schedules(self):
        for study,group in self.trials.items():
            for issue in ("missing","answer","order","controls","source","bytes","timer"):
                data = deepcopy(group[1])
                row = data["engines"]["forward"]["node"]["results"][r.KEY]
                if issue=="missing":
                    row["samples"]["Slop"].pop()
                elif issue=="answer":
                    row["hash"] ^= 1
                elif issue=="order":
                    data["orders"]["reverse"][0].reverse()
                elif issue=="controls":
                    data["modules"]["Copy"]["base"] += 4
                elif issue=="source":
                    data["sources"]["timed"]["sha256"] = "0"*64
                elif issue=="bytes":
                    row["checkedBytes"] -= 16
                else:
                    row["samples"]["C SIMD"][1] = 0
                meta = self.builds if study=="separate" else self.original
                with self.assertRaises(ValueError):
                    r.check_run(study,data,meta,{})

    def test_build(self):
        for issue in ("control","export","scalar","listing"):
            build = deepcopy(self.builds)
            modules = build["modules"]
            code = json.loads(gzip.decompress((r.HERE/"code.json.gz").read_bytes()))
            if issue=="control":
                modules["AS copy"]["sha256"] = modules["Full"]["sha256"]
            elif issue=="export":
                for name in ("Slop","Copy"):
                    modules[name]["maps"][r.KEY]["export"] = "map."+r.KEY
            elif issue=="scalar":
                modules["Rust"]["maps"][r.KEY]["vectors"] = 1
            else:
                code[modules["Slop"]["maps"][r.KEY]["listing"]].pop()
            with self.assertRaises(ValueError):
                r.check_build(build,code,self.original)

    def test_round_count(self):
        for study,expected in (("split",96),("prefix",192),("separate",224)):
            count = sum(len(run["orders"][side])*len(engines)
                        for run in self.trials[study] for side,engines in run["engines"].items())
            self.assertEqual(count,expected)


if __name__=="__main__":
    unittest.main()
