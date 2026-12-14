"""Regression tests for the counter's module, schedule and input controls."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import normalize_report
import record_report
from counter_memory import MAGIC, imported, verify_pair
from report import PREVIOUS, allocation_tables, check_layout, count_pairs, matched_tables, read

# Minimal count-like module with the same section order as the actual drivers.
# Two functions return their i32 argument. Memory has index zero.
DRIVER = MAGIC + bytes.fromhex(
    "01 06 01 60 01 7f 01 7f 03 03 02 00 00 05 03 01 00 12 "
    "07 0a 01 06 6d656d6f7279 02 00 0a 0b 02 04 00 20 00 0b 04 00 20 00 0b"
)


class CounterTests(unittest.TestCase):
    def test_same_instructions(self):
        adapted = imported(DRIVER)
        self.assertEqual(len(adapted), len(DRIVER) + 13)
        self.assertEqual(verify_pair(DRIVER, adapted)["code"]["bytes"], 13)
        with self.assertRaises(ValueError):
            verify_pair(DRIVER, adapted[:-2] + bytes([1, 11]))

    def test_unexpected_layout(self):
        for module in (DRIVER[:-1], DRIVER + b"\0", imported(DRIVER),
                       DRIVER.replace(b"\x05\x03\x01\x00\x12", b"\x05\x03\x01\x00\x01"),
                       MAGIC + bytes.fromhex("01 80 80 80 80 80 00")):
            with self.assertRaises(ValueError):
                imported(module)

    def test_instance_count(self):
        data = read("count.json")
        trial = data["engines"]["webkit"]
        check_layout(trial, data["modules"])
        trial["allocation"]["memories"] += 1
        with self.assertRaises(ValueError):
            check_layout(trial, data["modules"])

    def test_invalid_control(self):
        sample = read("allocation.json")
        counts = read("count.json")
        for action in ("schedule", "construction", "identity", "missing"):
            case = deepcopy(sample)
            trial = case["engines"]["webkit"]["reversed"]
            if action == "schedule":
                trial["order"]["4093"][0].reverse()
            if action == "construction":
                trial["allocation"]["construction"].reverse()
            if action == "identity":
                case["drivers"]["C aligned"]["code"]["sha256"] = "0" * 64
            if action == "missing":
                trial["samples"]["1048576"]["Kern SIMD 1"].pop()
            with patch("report.read", return_value=case), self.assertRaises(ValueError):
                allocation_tables(counts)

    def test_conversion_comparison(self):
        runs = [read(f"normalize-{mode}.json") for mode in ("forward", "reverse")]
        normalize_report.validate(runs)
        for action in ("tool", "direction", "order", "output", "size", "binary", "source", "sample", "host"):
            case = deepcopy(runs)
            run = case[1]
            engine = run["engines"]["node"]
            row = engine["cases"]["binary"]
            if action == "tool":
                run["versions"]["wasm2wat"] = "changed"
            if action == "direction":
                run["reverse"] = False
            if action == "order":
                row["order"][0].reverse()
            if action == "output":
                engine["verified"] -= 1
            if action == "size":
                engine["memory"]["Kern"] += 65536
            if action == "binary":
                for entry in case:
                    entry["modules"]["Kern SIMD"]["sha256"] = "0" * 64
            if action == "source":
                run["sources"].clear()
            if action == "sample":
                row["samples"]["Zig"].pop()
            if action == "host":
                run["conditions"]["observer"] = run["affinity"]
            with self.subTest(action=action), self.assertRaises(ValueError):
                normalize_report.validate(case)

    def test_conversion_history(self):
        runs = [read(normalize_report.HISTORY + f"normalize-{mode}.json")
                for mode in ("forward", "reverse")]
        normalize_report.validate(runs, revision=normalize_report.OLD)
        with self.assertRaises(ValueError):
            normalize_report.validate(runs)
        for run in runs:
            run["modules"]["Kern SIMD"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            normalize_report.validate(runs, revision=normalize_report.OLD)

    def test_archived_sdk(self):
        for revision in (normalize_report.OLD, normalize_report.COMPACT, normalize_report.PAIR):
            runs = [read(f"history/{revision}/normalize-{mode}.json") for mode in ("forward", "reverse")]
            normalize_report.validate(runs, revision=revision)
            runs[0]["sources"]["docs/web/chunks.mjs"] = "0" * 64
            with self.assertRaises(ValueError):
                normalize_report.validate(runs, revision=revision)

    def test_long_control_coverage(self):
        reference = read("normalize-forward.json")
        run = read("normalize-control-forward.json")
        for field in ("runtime", "fixture", "copy", "answer"):
            bad = deepcopy(run)
            engine = bad["engines"]["node"]
            if field == "runtime":
                del bad["engines"]["node"]
            if field == "fixture":
                del engine["cases"]["lf"]
            if field == "copy":
                engine["cases"]["crlf"]["samples"]["new B"].pop()
            if field == "answer":
                engine["verified"] -= 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                normalize_report.check_control(bad, reference, False)

    def test_conversion_controls(self):
        reference = read("normalize-forward.json")
        run = read("normalize-control-reverse.json")
        normalize_report.check_control(run, reference, True)
        for field in ("copies", "modules", "order", "memory"):
            bad = deepcopy(run)
            engine = bad["engines"]["webkit"]
            if field == "copies":
                bad["copies"]["old B"] = "Kern SIMD"
            if field == "modules":
                bad["modules"]["Kern SIMD"]["bytes"] -= 1
            if field == "order":
                engine["cases"]["dense"]["order"][0].reverse()
            if field == "memory":
                engine["memory"]["new A"] = 0
            with self.subTest(field=field), self.assertRaises(ValueError):
                normalize_report.check_control(bad, reference, True)

    def test_invalid_record_comparison(self):
        runs = [read(f"records-{mode}.json") for mode in record_report.ORDER]
        for action in ("rows", "salt", "stream", "layout", "caller", "checks", "identity"):
            case = deepcopy(runs)
            trial = case[0]["engines"]["node"]["literal"]
            row = trial["results"]["literal"]
            if action == "rows":
                trial["rows"] -= 1
            if action == "salt":
                row["salts"][0] ^= 1
            if action == "stream":
                trial["stream"]["Kern"][1] = float("nan")
            if action == "layout":
                row["order"][0].reverse()
            if action == "caller":
                del row["samples"]["Kern/wasm"]
            if action == "checks":
                trial["checks"] -= 1
            if action == "identity":
                case[0]["modules"]["Kern"]["driver"]["bytes"] -= 1
            with self.subTest(action=action), self.assertRaises(ValueError):
                record_report.validate(case, False)

    def test_invalid_matched_comparison(self):
        inputs = read("count.json"), read("count-offsets.json"), False
        sample = read("count-matched.json")
        for action in ("code", "source", "checks", "timing", "order", "layout", "binary"):
            case = deepcopy(sample)
            trial = case["engines"]["firefox"]["backward"]["rotating"]
            if action == "code":
                case["drivers"]["C++ paired"]["code"]["bytes"] += 1
            if action == "binary":
                case["drivers"]["Kern SIMD"] = case["drivers"]["C paired"]
            if action == "source":
                case["sources"]["count_matched.c"] = "0" * 64
            if action == "checks":
                trial["checks"] -= 1
            if action == "timing":
                trial["samples"]["64"]["C aligned"].pop()
            if action == "order":
                trial["order"]["64"][0].reverse()
            if action == "layout":
                trial["allocation"]["memories"] += 1
            with self.subTest(action=action), patch("report.read", return_value=case), self.assertRaises(ValueError):
                matched_tables(*inputs)

    def test_invalid_paired_comparison(self):
        inputs = (read("count.json"), read("count-offsets.json"),
                  read(f"history/{PREVIOUS}/count.json"), False)
        records = [read(f"count-pair{suffix}.json") for suffix in ("", "2", "3")]
        for action in ("occupancy", "checks", "identity", "time"):
            cases = deepcopy(records)
            trial = cases[1]["engines"]["node"]["8-rotating"]
            if action == "occupancy":
                trial["allocation"]["occupied"] = 0
            if action == "checks":
                trial["checks"] -= 1
            if action == "identity":
                cases[1]["drivers"]["Kern"] = cases[1]["drivers"][PREVIOUS]
            if action == "time":
                trial["samples"]["64"]["Kern"][0] = float("nan")
            with patch("report.read", side_effect=cases), self.assertRaises(ValueError):
                count_pairs(*inputs)


if __name__ == "__main__":
    unittest.main()
