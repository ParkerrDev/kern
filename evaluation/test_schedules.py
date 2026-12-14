"""Test the portable extract without needing access to the original machine."""
import gzip
import json
from pathlib import Path
import unittest

from evaluation.schedule_evidence import validate


class Schedules(unittest.TestCase):
    def setUp(self):
        folder = Path(__file__).with_name("evidence")
        self.runs = json.loads((folder/"ordered.json").read_bytes())
        self.previous = json.loads((folder/"schedules.json").read_bytes())

    def test_all(self):
        for arch, run, old in zip(("x86_64", "aarch64"), self.runs, self.previous, strict=True):
            validate(old, arch)
            self.assertEqual(len(old["observations"]), 40)
            self.assertEqual(sum(len(x["results"]) for x in old["observations"]), 72)
            validate(run, arch)
            rows = run["observations"]
            self.assertEqual(len(rows), 64)
            self.assertEqual(sum(len(x["results"]) for x in rows), 114)

    def test_pool_compiler(self):
        folder = Path(__file__).with_name("evidence")
        reports = json.loads((folder/"pool/schedules.json").read_bytes())
        profiles = json.loads((folder/"pool.json").read_bytes())
        for arch, run, profile in zip(("x86_64", "aarch64"), reports, profiles, strict=True):
            validate(run, arch)
            self.assertEqual(run["count"], 1230)
            self.assertEqual(run["compiler_sha256"], profile["compiler_sha256"])
            path = folder/"pool"/f"profiles-{arch}-fast.jsonl.gz"
            with gzip.open(path) as stream:
                images = {r["id"]: r.get("artifact_sha256") for r in map(json.loads, stream)
                          if r["kind"] == "observation"}
            rows = run["observations"]
            self.assertEqual(len(rows), 64)
            self.assertEqual(sum("rejected" in row for row in rows), 14)
            self.assertEqual(sum(len(row["results"]) for row in rows), 114)
            for row in rows:
                self.assertEqual(images[row["id"]], row.get("program_sha256"))

    def test_ordered_requires_exact_bytes(self):
        for run in self.runs:
            result = run["observations"][40]["results"][0]
            before = bytes.fromhex(result[1])
            # Swap whole worker streams while preserving the parent suffix.
            result[1] = (before[2:-1]+before[:2]+before[-1:]).hex()
            with self.assertRaisesRegex(ValueError,"unexpected worker output"):
                validate(run, run["target"])

    def test_missing_and_changed(self):
        for run in self.runs:
            rows = run["observations"]
            saved = rows.pop()
            with self.assertRaises(ValueError):
                validate(run, run["target"])
            rows.append(saved)
            first = rows[0]
            result = first["results"][0]
            for target, key, replacement in [(first,"id",saved["id"]), (result,1,"ff"+result[1][2:]),
                                              (result,0,2), (result,2,"ff"), (run,"scored",True)]:
                original = target[key]
                target[key] = replacement
                with self.assertRaises(ValueError):
                    validate(run, run["target"])
                target[key] = original
