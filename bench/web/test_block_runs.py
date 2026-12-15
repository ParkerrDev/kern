"""Check the integrity of the inline count comparison, including the warmup control."""
from copy import deepcopy
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import block_report as report
import block_diagnostics as check
import block_warmup as warm


class InlineBlocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples,cls.build,cls.versions = report.validate()
        cls.info = report.r.read(report.HISTORY/"compiled/diagnostics.json")
        cls.warm = report.r.read(report.HISTORY/"warmup/runs.json")

    def test_comparison(self):
        for change in ("probe","selected","copy","mode","prior","repeat","control","salt","count"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probes = data["order"]["modules"]
                row = data["compiled"]["engines"]["normal"]["node"]
                if change=="probe":
                    probes["Fifteen"] = probes["Low"]
                elif change=="selected":
                    probes["Outside"],probes["Full"] = probes["Full"],probes["Outside"]
                elif change=="copy":
                    data["tails"]["modules"]["Copy"] = probes["Low"]
                elif change=="mode":
                    data["repeat"]["modes"]["cross"][1] -= 1
                elif change=="prior":
                    build["original"]["Prior"]["bytes"] += 1
                elif change=="repeat":
                    data["repeat"]["engines"]["normal"]["node"] = row
                elif change=="control":
                    probes["Fifteen"],probes["First"] = probes["First"],probes["Fifteen"]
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
        for change in ("caller","counter","marker","trap","listing","reference","mixed","switch","decision"):
            with self.subTest(change=change):
                data = deepcopy(self.info)
                old = data["bodies"]["Prior"]
                current = data["bodies"]["Slop"]
                if change=="counter":
                    current["counter"]["bytes"] += 1
                elif change=="caller":
                    current["caller"] = old["caller"]
                elif change=="marker":
                    data["engines"]["node"]["totals"]["only-Prior"]["checked"] -= 1
                elif change=="trap":
                    data["engines"]["webkit"]["totals"]["after-Slop"]["faults"] -= 1
                elif change=="listing":
                    next(iter(data["listings"].values())).pop()
                elif change=="reference":
                    data["callers"]["Prior"]["64"]["listing"]["bytes"] += 1
                elif change=="mixed":
                    data["exports"]["before"]["Slop"]["bytes"] += 1
                elif change=="switch":
                    data["switched"]["Slop"]["128"]["caller"]["bytes"] += 1
                else:
                    row = data["switched"]["Prior"]["128"]
                    row["inlined"] = not row["inlined"]
                with self.assertRaises(ValueError):
                    check.validate(data,self.build,self.versions)

    def test_warmup(self):
        warm.validate(self.warm,self.build,self.versions["node"])
        for change in ("order","intro","mask","salt","module","version","repeat","checks","samples","coverage"):
            with self.subTest(change=change):
                data = deepcopy(self.warm)
                trial = data["trials"][0]
                row = trial["data"]
                if change=="order":
                    # The balanced eight-process sequence is a palindrome.
                    # Swap the treatments in one pair to change its order.
                    data["trials"][0],data["trials"][1] = data["trials"][1],data["trials"][0]
                elif change=="intro":
                    trial["first"] = "double"
                elif change=="mask":
                    trial["widths"]["intro"][0] += 1
                elif change=="salt":
                    row["results"]["even"]["salts"][0] += 1
                elif change=="module":
                    data["modules"]["PriorCopy"] = data["modules"]["Slop"]
                elif change=="version":
                    row["version"] = "unknown"
                elif change=="repeat":
                    data["trials"][-1]["data"] = row
                elif change=="checks":
                    row["checks"] -= 1
                elif change=="samples":
                    row["results"]["intro"]["samples"]["Prior"][0] = float("inf")
                else:
                    data["trials"].pop()
                with self.assertRaises(ValueError):
                    warm.validate(data,self.build,self.versions["node"])

    def test_archive(self):
        with TemporaryDirectory() as name:
            root = copytree(report.HISTORY,Path(name)/"study")
            report.check_archive(root)
            path = root/"warmup/runs.json"
            data = report.r.read(path)
            # Even a reorder that preserves every treatment label
            # changes the raw archive hash.
            data["trials"].reverse()
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"Changed inline count archive"):
                report.check_archive(root)

    def test_replay(self):
        with TemporaryDirectory() as name, patch.object(report.runs,"HERE",Path(name)):
            folder = report.runs.HERE
            (folder/"builds.json").write_text(json.dumps(self.build))
            (folder/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (folder/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                report.runs.study().replay()
            with self.assertRaisesRegex(ValueError,"Changed warmup driver"):
                warm.drivers(self.build)


if __name__=="__main__":
    unittest.main()
