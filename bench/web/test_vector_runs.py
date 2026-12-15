"""Guard the vector scan results, duplicate controls and repeat."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import scan_vector_report as report
from scan_vector_report import runs


class VectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples, cls.build, _ = report.validate()

    def test_inputs(self):
        for change in ("probe","common","selected","duplicate","row","salt","lost","source","repeat","peer","native"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probe = data["probes"]["modules"]
                trial = data["compiled"]["engines"]["normal"]["node"]
                row = trial["results"]["aligned"]
                if change == "probe":
                    probe["Nested"] = probe["Groups"]
                elif change == "common":
                    probe["Rise"],probe["Groups"] = probe["Groups"],probe["Rise"]
                elif change == "selected":
                    late = data["split"]["modules"]
                    late["Wide"],late["Front"] = late["Front"],late["Wide"]
                elif change == "duplicate":
                    probe["Copy"] = probe["Nested"]
                elif change == "row":
                    data["compiled"]["modes"]["upper"][0] += 1
                elif change == "salt":
                    row["salts"][1] += 1
                elif change == "lost":
                    row["samples"]["Slop"].pop()
                elif change == "source":
                    data["probes"]["sources"]["vector_probes.py"]["bytes"] += 1
                elif change == "repeat":
                    data["repeat"]["engines"]["normal"]["node"] = trial
                elif change == "peer":
                    build["original"]["AssemblyScript"]["bytes"] += 1
                else:
                    build["native"]["Prior"]["driver"]["bytes"] += 1

                def read(path):
                    return build if path.name=="builds.json" else data[path.parent.name]

                with patch.object(report.r,"read",read), self.assertRaises(ValueError):
                    report.validate()

    def test_agreement_requires_both_schedules(self):
        data = deepcopy(self.samples)
        def set_times(tag,side,slop,copy):
            times = data[tag]["engines"][side]["node"]["results"]["one"]["samples"]
            for name in times:
                times[name] = [{"Slop":slop,"Copy":copy}.get(name,4)] * runs.ROUNDS

        def check(expected):
            for peer in (False,True):
                self.assertEqual(report.stable(data,"node","one",peer),expected)

        for tag in report.TESTS:
            for side in report.r.p.SIDES:
                set_times(tag,side,2,2)
        check("lead")
        set_times("repeat","reversed",4,4)
        check("other")
        set_times("repeat","reversed",2,6)
        check("other")
        for tag in report.TESTS:
            for side in report.r.p.SIDES:
                set_times(tag,side,5,5)
        check("loss")

    def test_width_record(self):
        code = report.code
        data = report.r.read(report.HISTORY/"compiled/widths.json")
        code.validate(data,self.build)
        for change in ("driver","missing","size","listing"):
            with self.subTest(change=change):
                item = deepcopy(data)
                rows = item["callers"]["Slop"]
                if change == "driver":
                    item["inputs"]["drivers"]["Slop"] = item["inputs"]["drivers"]["Prior"]
                elif change == "missing":
                    del rows["96"]
                elif change == "size":
                    rows["64"]["instruction_bytes"] -= 1
                else:
                    rows["32"]["listing"]["sha256"] = ""
                with self.assertRaises(ValueError):
                    code.validate(item,self.build)

    def test_disassembly(self):
        extract = report.code.listing
        text = ("index: 2\nkind: wasm function\ncompiler: TurboFan\n"
                "Instructions (size = 3)\n0x1000 0 90 nop\n0x1001 1 ebfd jmp 0x1000  <+0x0>\n\n")
        same = text.replace("0x1000","0x5000").replace("0x1001","0x5001")
        self.assertEqual(extract(text,2),extract(same,2))
        self.assertNotEqual(extract(text,2),extract(text.replace("<+0x0>","<+0x1>"),2))
        with self.assertRaises(ValueError):
            extract(text.replace("size = 3","size = 4"),2)
        with self.assertRaises(ValueError):
            extract(text.replace("1 ebfd","2 ebfd"),2)

    def test_repeat_requires_identical_driver(self):
        with TemporaryDirectory() as name, patch.object(runs,"HERE",Path(name)):
            (runs.HERE/"builds.json").write_text(json.dumps(self.build))
            (runs.HERE/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (runs.HERE/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                runs.replay()


if __name__ == "__main__":
    unittest.main()
