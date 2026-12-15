"""Guard the length and store results, duplicate controls and repeat."""
from copy import deepcopy
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import placement_report as report
from placement_report import runs


class PlacementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples, cls.build, cls.versions = report.validate()

    def test_inputs(self):
        for change in ("probe","common","selected","duplicate","row","salt","lost","source","repeat","peer","native"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probe = data["probes"]["modules"]
                trial = data["compiled"]["engines"]["normal"]["node"]
                row = trial["results"]["aligned"]
                if change == "probe":
                    probe["Early"] = probe["Hold"]
                elif change == "common":
                    probe["Prior"] = probe["Copy"] = data["guard"]["modules"]["Tiny"]
                elif change == "selected":
                    late = data["guard"]["modules"]
                    late["Cold"],late["Lead"] = late["Lead"],late["Cold"]
                elif change == "duplicate":
                    probe["Copy"] = probe["Early"]
                elif change == "row":
                    data["compiled"]["modes"]["upper"][0] += 1
                elif change == "salt":
                    row["salts"][1] += 1
                elif change == "lost":
                    row["samples"]["Slop"].pop()
                elif change == "source":
                    data["probes"]["sources"]["placement_probes.py"]["bytes"] += 1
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

    def test_archive_detects_changes_outside_tables(self):
        with TemporaryDirectory() as name:
            root = copytree(report.HISTORY,Path(name)/"placement")
            report.check_archive(root)
            path = root/"repeat/runs.json"
            data = report.r.read(path)
            data["conditions"]["gaps"].append("changed")
            path.write_text(json.dumps(data))
            self.assertEqual(report.render(root),report.render())
            with self.assertRaisesRegex(ValueError,"Changed placement archive"):
                report.check_archive(root)

    def test_normalize_constant_address(self):
        code = "407 REX.W movq r10,0x55443322\n411 vpmaddubsw xmm1,xmm1,[r10]\n"
        changed = code.replace("55443322","33112244")
        normalize = report.diagnostics.helper_code
        self.assertEqual(normalize(code),normalize(changed))
        immediate = code.replace("vpmaddubsw xmm1,xmm1,[r10]","vmovq xmm1,r10")
        self.assertEqual(normalize(immediate),immediate)
        self.assertNotEqual(normalize(code),normalize(code.replace("xmm1","xmm2")))

    def test_diagnostics(self):
        data = report.r.read(report.HISTORY/"compiled/diagnostics.json")
        verify = report.diagnostics.validate
        verify(data,self.build,self.versions)
        for change in ("driver","missing","warmup","version","helper","source","listing","totals"):
            with self.subTest(change=change):
                item = deepcopy(data)
                caller = item["callers"]["Slop"]
                case = item["modules"]["256-63"]
                if change == "driver":
                    caller["driver"] = item["callers"]["Prior"]["driver"]
                elif change == "missing":
                    del item["modules"]["47-127"]
                elif change == "warmup":
                    del item["helpers"]["C"]["384"]
                elif change == "version":
                    item["engines"]["node"]["version"] = "unknown"
                elif change == "helper":
                    case["Slop"]["helper"] = True
                elif change == "source":
                    case["source"]["bytes"] += 1
                elif change == "listing":
                    caller["lines"].pop()
                else:
                    item["engines"]["node"]["totals"]["256-63-Slop"]["faults"] -= 1
                with self.assertRaises(ValueError):
                    verify(item,self.build,self.versions)

    def test_repeat_requires_identical_driver(self):
        with TemporaryDirectory() as name, patch.object(runs,"HERE",Path(name)):
            (runs.HERE/"builds.json").write_text(json.dumps(self.build))
            (runs.HERE/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (runs.HERE/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                runs.study().replay()


if __name__ == "__main__":
    unittest.main()
