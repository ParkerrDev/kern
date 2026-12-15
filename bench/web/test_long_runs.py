"""Exercise the long count archive and its binary and timing controls."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import long_report as report
import long_diagnostics as check


class LongCounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples,cls.build,cls.versions = report.validate()
        cls.info = report.r.read(report.HISTORY/"compiled/diagnostics.json")

    def test_inputs(self):
        for change in ("probe","selected","copy","mode","prior","repeat","count","control","salt"):
            with self.subTest(change=change):
                data = deepcopy(self.samples)
                build = deepcopy(self.build)
                probes = data["exits"]["modules"]
                row = data["compiled"]["engines"]["normal"]["node"]
                if change=="probe":
                    probes["Rise"] = probes["Compact"]
                elif change=="selected":
                    probes["Direct"],probes["Return"] = probes["Return"],probes["Direct"]
                elif change=="copy":
                    data["tail"]["modules"]["Copy"] = probes["Guard"]
                elif change=="mode":
                    data["repeat"]["modes"]["large"][1] -= 1
                elif change=="prior":
                    build["original"]["Prior"]["bytes"] += 1
                elif change=="repeat":
                    data["repeat"]["engines"]["normal"]["node"] = row
                elif change=="control":
                    probes["Guard"],probes["Thin"] = probes["Thin"],probes["Guard"]
                elif change=="salt":
                    row["results"]["double"]["salts"][0] += 1
                else:
                    row["results"]["block"]["samples"]["Slop"].pop()

                def read(path):
                    return build if path.name=="builds.json" else data[path.parent.name]

                with patch.object(report.r,"read",read), self.assertRaises(ValueError):
                    report.validate()

    def test_diagnostics(self):
        check.validate(self.info,self.build,self.versions)
        for change in ("caller","counter","header","marker","trap","listing","reference","mixed"):
            with self.subTest(change=change):
                data = deepcopy(self.info)
                old = data["bodies"]["Prior"]
                current = data["bodies"]["Slop"]
                if change=="counter":
                    current["counter"] = old["counter"]
                elif change in ("header","caller"):
                    current[change]["bytes"] += 1
                elif change=="marker":
                    data["engines"]["node"]["totals"]["only-Prior"]["checked"] -= 1
                elif change=="trap":
                    data["engines"]["webkit"]["totals"]["after-Slop"]["faults"] -= 1
                elif change=="listing":
                    next(iter(data["listings"].values())).pop()
                elif change=="reference":
                    data["helpers"]["C"]["128"]["instruction_bytes"] -= 1
                else:
                    data["exports"]["before"]["Slop"]["bytes"] -= 1
                with self.assertRaises(ValueError):
                    check.validate(data,self.build,self.versions)

    def test_lengths(self):
        for n,raw in [(0,b"\0"),(128,b"\x80\1"),(4294967295,b"\xff\xff\xff\xff\x0f")]:
            self.assertEqual(check.u32(BytesIO(raw)),n)
        for raw in [b"",b"\x80",b"\xff"*5,b"\x80"*4+b"\x10"]:
            with self.assertRaises(ValueError):
                check.u32(BytesIO(raw))
        head = b"\0asm\1\0\0\0\1\0\2\0\3\0\7\0\x0a"
        for code in (b"\1\0",b"\1\3",b"\3\3\1\0",b"\x07\3"+3*b"\1\x0b"+b"\0"):
            with self.assertRaises(ValueError):
                check.bodies(head+code)

    def test_archive(self):
        with TemporaryDirectory() as name:
            root = copytree(report.HISTORY,Path(name)/"study")
            report.check_archive(root)
            path = root/"probes/runs.json"
            data = report.r.read(path)
            data["conditions"]["gaps"].append("changed")
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError,"Changed long-count archive"):
                report.check_archive(root)

    def test_repeat(self):
        with TemporaryDirectory() as name, patch.object(report.runs,"HERE",Path(name)):
            folder = report.runs.HERE
            (folder/"builds.json").write_text(json.dumps(self.build))
            (folder/"runs.json").write_text(json.dumps(self.samples["compiled"]))
            (folder/"Slop.driver.wasm").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"Changed Slop driver"):
                report.runs.study().replay()


if __name__=="__main__":
    unittest.main()
