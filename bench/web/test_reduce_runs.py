"""Check the archived comparison, replay, optimization traces and rejected probes."""
from copy import deepcopy
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import reduce_report as report
import reduce_diagnostics as check
import reduce_warmup as warm


class CountReduction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples,cls.build,cls.versions = report.validate()
        cls.info = report.r.read(report.HISTORY/"compiled/diagnostics.json")
        cls.warm = report.r.read(report.HISTORY/"warmup/runs.json")

    def test_comparison(self):
        for change in ("selection","copy","probe","mode","prior","repeat","salt","count"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probes = data["inline"]["modules"]
                row = data["compiled"]["engines"]["normal"]["node"]
                if change=="selection":
                    probes["InWords"],probes["InBoth"] = probes["InBoth"],probes["InWords"]
                elif change=="copy":
                    probes["Copy"] = probes["Inline"]
                elif change=="probe":
                    steps = data["steps"]["modules"]
                    steps["Product"],steps["Down"] = steps["Down"],steps["Product"]
                elif change=="mode":
                    data["repeat"]["modes"]["even"][1] -= 1
                elif change=="prior":
                    build["original"]["Prior"]["bytes"] += 1
                elif change=="repeat":
                    data["repeat"]["engines"]["normal"]["node"] = row
                elif change=="salt":
                    row["results"]["block"]["salts"][0] += 1
                else:
                    row["results"]["block"]["samples"]["Slop"].pop()

                def read(path):
                    return build if path.name=="builds.json" else data[path.parent.name]

                with patch.object(report.r,"read",read), self.assertRaises(ValueError):
                    report.validate()

    def test_diagnostics(self):
        check.validate(self.info,self.build,self.versions)
        for change in ("caller","counter","wrapper","valid","trap","listing","reference","mixed","switch","decision"):
            with self.subTest(change=change):
                data = deepcopy(self.info)
                old = data["bodies"]["Prior"]
                current = data["bodies"]["Slop"]
                if change=="counter":
                    current["counter"] = old["counter"]
                elif change=="caller":
                    current["caller"] = old["caller"]
                elif change=="wrapper":
                    current["wrapper"]["sha256"] = "0"*64
                elif change=="valid":
                    data["engines"]["node"]["totals"]["only-Prior"]["checked"] -= 1
                elif change=="trap":
                    data["engines"]["webkit"]["totals"]["after-Slop"]["faults"] -= 1
                elif change=="listing":
                    next(iter(data["listings"].values())).pop()
                elif change=="reference":
                    data["callers"]["Prior"]["64"]["listing"]["bytes"] += 1
                elif change=="mixed":
                    data["exports"]["before"]["Slop"]["sha256"] = "0"*64
                elif change=="switch":
                    data["switched"]["Slop"]["128"]["caller"]["bytes"] += 1
                else:
                    data["switched"]["Slop"]["128"]["inlined"] = True
                with self.assertRaises(ValueError):
                    check.validate(data,self.build,self.versions)

    def test_warmup(self):
        warm.validate(self.warm,self.build,self.versions["node"])
        saved = warm.previous.HERE,warm.previous.runs,warm.previous.sources
        for change in ("order","samples","driver","fingerprint","coverage"):
            with self.subTest(change=change):
                data = deepcopy(self.warm)
                if change=="order":
                    data["trials"][0],data["trials"][1] = data["trials"][1],data["trials"][0]
                elif change=="samples":
                    data["trials"][0]["data"]["results"]["intro"]["samples"]["Slop"][0] = float("inf")
                elif change=="driver":
                    data["modules"]["PriorCopy"] = data["modules"]["Slop"]
                elif change=="fingerprint":
                    del data["sources"]["reduce_warmup.py"]
                else:
                    data["trials"].pop()
                with self.assertRaises(ValueError):
                    warm.validate(data,self.build,self.versions["node"])
                self.assertEqual(saved,(warm.previous.HERE,warm.previous.runs,warm.previous.sources))

    def test_archive(self):
        with TemporaryDirectory() as name:
            root = copytree(report.HISTORY,Path(name)/"study")
            report.check_archive(root)
            path = root/"steps/runs.json"
            data = report.r.read(path)
            data["engines"]["normal"]["node"]["results"]["even"]["samples"]["Step32"].reverse()
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"Changed reduction archive"):
                report.check_archive(root)

    def test_replay(self):
        with TemporaryDirectory() as name, patch.object(report.runs,"HERE",Path(name)):
            folder = report.runs.HERE
            (folder/"builds.json").write_text(json.dumps(self.build))
            (folder/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (folder/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                report.runs.study().replay()
            with warm.experiment() as trial,self.assertRaisesRegex(ValueError,"Changed warmup driver"):
                trial.drivers(self.build)


if __name__=="__main__":
    unittest.main()
