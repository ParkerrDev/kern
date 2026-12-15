"""Verify map runtime variants, controls and archived decisions."""
import copy
import csv
import io
import json
import unittest

from evaluation.micro import bulk, digest, map_path_results as result, map_paths as study, two_fields


class MapPaths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((study.ARCHIVE/"programs.json").read_bytes())

    def test_images(self):
        info = self.data["inputs"]
        self.assertEqual(info["compiler"],study.COMPILER)
        self.assertEqual(set(info["versions"]),set(study.PATCHES))
        self.assertEqual(len({p[0] for p in info["versions"].values()}),4)
        for key in ("rows","pairs"):
            self.assertEqual(info["changes"][key],digest((study.ARCHIVE/(key+".patch")).read_bytes()))
        pinned = json.loads((study.scalar_slots.PUBLISHED/"programs.json").read_bytes())
        previous = pinned["reports"]["operations"]["inputs"]["programs"]
        for mode in study.images.MODES:
            programs = {n:info["programs"][mode+"/"+n] for n in result.NAMES}
            self.assertEqual(programs["Kern"],programs["Same"])
            self.assertEqual(len({programs[n]["image"] for n in study.PATCHES}),4)
            self.assertEqual(len({programs[n]["source"] for n in study.PATCHES}),1)
            for name in ("Clang","GCC","Rust","Scalar"):
                ref = "Kern" if name=="Scalar" else name
                self.assertEqual(programs[name],previous[mode+"/"+ref])
        self.assertEqual(info["programs"]["process/Kern"]["source"],digest(bulk.source().encode()))

    def test_orders_and_decisions(self):
        original = two_fields.NAMES
        cases = [(m,k) for m in study.images.MODES for k in self.data["inputs"]["cases"]]
        self.assertEqual(len(cases),30)
        for group,(names,seeds) in study.GROUPS.items():
            report = self.data["reports"][group]
            self.assertEqual([o["seed"] for o in report["observations"]],list(seeds))
            with study.group_names(names):
                for index in (0,1):
                    paths = [study.scalar_slots.slot_name(m,n,index,False)
                             for m in study.images.MODES for n in names]
                    self.assertEqual(len(set(paths)),10)
                    self.assertEqual({len(p) for p in paths},{2})
            self.assertEqual(two_fields.NAMES,original)
            expected = {f"{m}/{k}/{p}" for m,k in cases for p in names[1:]}
            self.assertEqual(set(report["measurements"]),expected)
            self.assertEqual({k:two_fields.verdict(v) for k,v in report["measurements"].items()},
                             report["verdicts"])

    def test_counters(self):
        meta = self.data["inputs"]
        counts = self.data["hardware"]
        result.check_counts(counts,meta)
        self.assertEqual(sum(map(len,counts["values"].values())),540)
        broken = copy.deepcopy(counts)
        broken["values"]["base/Kern"].pop()
        with self.assertRaises(ValueError):
            result.check_counts(broken,meta)
        self.assertEqual(result.lower([8,9],[9,10]),"open")
        self.assertEqual(result.lower([8,9],[10,11]),"lower")
        self.assertEqual(result.lower([8,9],[6,7]),"higher")

    def test_control_veto(self):
        hw = copy.deepcopy(self.data["hardware"]["values"])
        reports = copy.deepcopy(self.data["reports"])
        text = result.table(reports,hw)
        self.assertEqual(text,(study.ARCHIVE/"comparisons.csv").read_text())
        self.assertEqual(len(list(csv.DictReader(io.StringIO(text)))),240)
        reports["changes"]["verdicts"]["process/base/Same"] = "slower"
        reports["peers"]["verdicts"]["process/base/GCC"] = "faster"
        hw["base/Same"] = [1]*4
        rows = list(csv.DictReader(io.StringIO(result.table(reports,hw))))
        affected = [r for r in rows if (r["mode"],r["case"])==("process","base")]
        self.assertEqual(len(affected),8)
        self.assertEqual({(r["time"],r["instructions"]) for r in affected},{("open","open")})
