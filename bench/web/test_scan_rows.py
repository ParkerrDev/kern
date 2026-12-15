"""Reject altered source loops, swapped schedules and gaps in the evidence."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import scan_probes
import scan_repeat
from scan_report import HISTORY, builds, collect, rank, rebuild, validate, verdicts


class RowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runs, manifests, cls.versions = collect(HISTORY)
        cls.sample = runs["final"]
        cls.info = manifests["final"]

    def test_series(self):
        for change in ("salt", "order", "checks", "creation", "sample", "nonfinite", "lengths", "engine"):
            with self.subTest(change):
                data = deepcopy(self.sample)
                trial = data["engines"]["reversed"]["node"]
                row = trial["results"]["aligned"]
                if change == "salt":
                    row["salts"][0] ^= 1
                elif change == "order":
                    row["order"][2].reverse()
                elif change == "checks":
                    trial["checks"] -= 1
                elif change == "creation":
                    trial["creation"].reverse()
                elif change == "sample":
                    row["samples"]["Prior"].pop()
                elif change == "nonfinite":
                    row["samples"]["Slop"][1] = float("nan")
                elif change == "lengths":
                    data["modes"]["tiny"][1] = 1
                else:
                    del data["engines"]["normal"]["firefox"]
                with self.assertRaises(ValueError):
                    validate("final", data, self.versions.copy())

    def test_controls(self):
        for name in ("Slop", "Copy", "C", "C++"):
            data = deepcopy(self.sample)
            data["modules"][name]["driver"]["bytes"] += 1
            with self.assertRaises(ValueError):
                validate("final", data, self.versions.copy())

    def test_loop(self):
        for name in self.info["native"]:
            info = deepcopy(self.info)
            info["native"][name]["caller"] += 1
            with self.assertRaises(ValueError):
                builds("final", info, self.sample, self.versions)

    def test_probe_keeps_the_compiled_copy(self):
        def write_probe():
            (scan_probes.HERE / "Copy.driver.wasm").write_bytes(b"prior")
            return {}, {}

        with TemporaryDirectory() as name, patch.object(scan_probes, "HERE", Path(name)):
            target = Path(name) / "Copy.driver.wasm"
            target.write_bytes(b"compiled")
            with patch.object(scan_probes, "probes", write_probe):
                rebuild("loops")
            self.assertEqual(scan_probes.HERE, Path(name))
            self.assertEqual(target.read_bytes(), b"compiled")

    def test_repeat_requires_matching_drivers(self):
        with TemporaryDirectory() as name, patch.object(scan_repeat, "HERE", Path(name)):
            folder = Path(name) / "final"
            folder.mkdir()
            (folder / "builds.json").write_text(json.dumps(self.info))
            (folder / "runs.json").write_text(json.dumps(self.sample))
            (Path(name) / "Slop.driver.wasm").write_bytes(b"invalid")
            with self.assertRaisesRegex(ValueError, "Changed driver Slop"):
                scan_repeat.replay(0)

    def test_order_reversal_and_noise(self):
        data = deepcopy(self.sample)
        for side, engines in data["engines"].items():
            samples = engines["webkit"]["results"]["tiny"]["samples"]
            for values in samples.values():
                values[:] = [5]*len(values)
            samples["Slop"][:] = [3 if side == "normal" else 6]*len(samples["Slop"])
        med, best, result, paired, gap, close, stable, old = verdicts(data,"webkit","tiny")
        self.assertEqual(result, "lead")
        self.assertEqual(old, "lead")
        self.assertEqual(rank(med["Slop"], med[best]), result)
        self.assertEqual(paired.count("lead"), data["rounds"])
        self.assertEqual(paired.count("loss"), data["rounds"])
        self.assertEqual(gap, 0.5)
        self.assertTrue(close)
        self.assertFalse(stable)


if __name__ == "__main__":
    unittest.main()
