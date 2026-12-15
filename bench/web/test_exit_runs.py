"""Check archive coverage, control identities and reproducibility of the count study."""
from copy import deepcopy
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import exit_report as report
import exit_diagnostics as check
import exit_warmup as warm


class VectorExits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples,cls.build,cls.versions = report.validate()
        cls.info = report.r.read(report.HISTORY/"compiled/diagnostics.json")
        cls.warm = report.r.read(report.HISTORY/"warmup/runs.json")

    def test_comparison(self):
        for change in ("selection","copy","probe","mode","prior","repeat","salt","count","alignment"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probes = data["groups"]["modules"]
                row = data["compiled"]["engines"]["normal"]["node"]
                if change=="selection":
                    probes["Inside"],probes["Outside"] = probes["Outside"],probes["Inside"]
                elif change=="copy":
                    probes["Copy"] = probes["Early"]
                elif change=="probe":
                    probes["Twice"],probes["Wrap"] = probes["Wrap"],probes["Twice"]
                elif change=="mode":
                    data["repeat"]["modes"]["stepped"][0] += 1
                elif change=="prior":
                    build["original"]["Prior"]["bytes"] += 1
                elif change=="repeat":
                    data["repeat"]["engines"]["normal"]["node"] = row
                elif change=="salt":
                    row["results"]["around"]["salts"][0] += 1
                elif change=="alignment":
                    data["align"]["modes"]["twice"][1] -= 1
                else:
                    row["results"]["limit"]["samples"]["Slop"].pop()

                def read(path):
                    return build if path.name=="builds.json" else data[path.parent.name]

                with patch.object(report.r,"read",read), self.assertRaises(ValueError):
                    report.validate()

    def test_diagnostics(self):
        check.validate(self.info,self.build,self.versions)
        for change in ("caller","header","wrapper","valid","trap","listing","reference","mixed","warmup","clang"):
            with self.subTest(change=change):
                data = deepcopy(self.info)
                current = data["bodies"]["Slop"]
                if change=="caller":
                    current["caller"] = data["bodies"]["Prior"]["caller"]
                elif change in ("wrapper","header"):
                    current[change]["sha256"] = "0"*64
                elif change=="valid":
                    data["engines"]["node"]["totals"]["only-Prior"]["checked"] -= 1
                elif change=="trap":
                    data["engines"]["webkit"]["totals"]["after-Slop"]["faults"] -= 1
                elif change=="listing":
                    next(iter(data["listings"].values())).pop()
                elif change=="clang":
                    data["clang"]["subtractions"] = 0
                elif change=="reference":
                    data["callers"]["Prior"]["64"]["listing"]["bytes"] += 1
                elif change=="mixed":
                    data["exports"]["before"]["Slop"]["bytes"] += 1
                else:
                    del data["callers"]["Slop"]["2048"]
                with self.assertRaises(ValueError):
                    check.validate(data,self.build,self.versions)

    def test_warmup(self):
        warm.validate(self.warm,self.build,self.versions["node"])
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
                    del data["sources"]["exit_warmup.py"]
                else:
                    data["trials"].pop()
                with self.assertRaises(ValueError):
                    warm.validate(data,self.build,self.versions["node"])
                self.assertEqual(warm.previous.MODES,tuple(warm.previous.BYTES))
                self.assertIsNot(warm.previous.runs,report.runs)
                self.assertIsNot(warm.previous.BYTES,warm.WIDTHS)

    def test_review(self):
        data = dict(self.samples)
        review = report.review
        records = review.validate(report.HISTORY,data,self.build,self.versions)
        for change in ("missing","trials","count","flags","driver","replay"):
            with self.subTest(change=change):
                info = deepcopy(records)
                run = deepcopy(data["review"])
                if change=="missing":
                    del info["repeat"]
                elif change=="trials":
                    info["review"]["trials"][0]["side"] = "reversed"
                elif change=="count":
                    info["compiled"]["samples"] -= 1
                elif change=="flags":
                    info["compiled"]["changes"] = []
                elif change=="driver":
                    run["modules"]["Prior"] = run["modules"]["Slop"]
                else:
                    run["engines"]["normal"]["webkit"] = data["compiled"]["engines"]["normal"]["webkit"]
                with patch.object(report.r,"read",side_effect=[run,info]),self.assertRaises(ValueError):
                    review.validate(report.HISTORY,dict(self.samples),self.build,self.versions)
                self.assertEqual(len(report.r.p.ENGINES),4)

    def test_archive(self):
        with TemporaryDirectory() as name:
            root = copytree(report.HISTORY,Path(name)/"study")
            report.check_archive(root)
            path = root/"align/runs.json"
            data = report.r.read(path)
            data["engines"]["normal"]["node"]["results"]["prefix"]["samples"]["Off"][0] += 1
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"Changed vector exit archive"):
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
