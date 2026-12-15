"""Failures the Slop field tables must reject."""
from copy import deepcopy
import unittest

from field_report import (HISTORY, check_long, check_short, check_sdk, collect, fields,
                          outcome, read, validate_manifest)


class Fields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs, cls.versions = collect(HISTORY)
        cls.compiled = cls.runs["fields"]
        cls.manifest = read(HISTORY / "fields/manifest.json")

    def test_short(self):
        for error in ("creation", "length", "order", "salt", "missing", "zero", "clock", "checks"):
            with self.subTest(error):
                trial = deepcopy(self.compiled["mixed"]["engines"]["normal"]["node"])
                row = trial["results"]["mixed"]
                key = "Slop variable/wasm"
                if error == "creation":
                    trial["creation"].reverse()
                elif error == "length":
                    trial["rows"] -= 1
                elif error == "order":
                    row["order"][0].reverse()
                elif error == "salt":
                    row["salts"][0] ^= 1
                elif error == "missing":
                    del row["samples"][key]
                elif error == "zero":
                    row["samples"][key][1] = 0
                elif error == "clock":
                    row["samples"][key][1] = float("inf")
                else:
                    trial["checks"] -= 1
                with self.assertRaises(ValueError):
                    check_short(trial, fields.NAMES, "mixed", fields.ROUNDS, False)

    def test_long(self):
        for error in ("copies", "align", "checks", "passes", "order"):
            trial = deepcopy(self.compiled["rotating"]["engines"]["reversed"]["firefox"])
            if error == "copies":
                trial["allocation"]["memories"] += 1
            elif error == "align":
                trial["mask"] = 0
            elif error == "checks":
                trial["validationChecks"] -= 1
            elif error == "passes":
                trial["passes"]["1021"] -= 1
            else:
                trial["order"]["64"][1].reverse()
            with self.assertRaises(ValueError):
                check_long(trial, "rotating", True)

    def test_modules(self):
        for name in fields.NAMES:
            manifest = deepcopy(self.manifest)
            manifest["modules"][name]["driver"]["bytes"] += 1
            with self.assertRaises(ValueError):
                validate_manifest(manifest, manifest["modules"], self.versions)

    def test_sdk(self):
        old, new = self.manifest["previous"], self.manifest["current"]
        check_sdk(old, new)
        for name in fields.SDK:
            with self.assertRaises(ValueError):
                check_sdk(old, {**new, name:old[name]})
            with self.assertRaises(ValueError):
                check_sdk({**old, name:new[name]}, new)

    def test_two_orders(self):
        trial = deepcopy(self.compiled["dynamic"])
        for side, engines in trial["engines"].items():
            samples = engines["node"]["results"]["dynamic"]["samples"]
            for values in samples.values():
                values[:] = [2]*fields.ROUNDS
            samples["Slop variable/js"][:] = [1 if side == "normal" else 3]*fields.ROUNDS
        _, result, prior, stable, _, pair, _, _ = outcome(trial, "node", "dynamic", "js")
        self.assertEqual((result, prior, stable), ("tie", "tie", False))
        self.assertEqual(pair, dict(lead=fields.ROUNDS, loss=fields.ROUNDS))


if __name__ == "__main__":
    unittest.main()
