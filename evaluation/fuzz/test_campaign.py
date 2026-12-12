"""Offline tests for the public campaign harness. No toolchain required."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from evaluation.contract import canonical
from evaluation.fuzz import campaign as c
from evaluation.fuzz import language as lang


class Campaign(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    @staticmethod
    def good(recipe, tools, work):
        return dict(category=recipe["category"], expected=1, observed=1, matched=True, input_bytes=1)

    def save(self, path, side_effect=None, count=3):
        with patch.object(c, "binaries", return_value={"fake": Path(__file__)}), \
             patch.object(lang, "run", side_effect=side_effect or self.good):
            return c.run(path, lang.FRONTEND, 8, count)

    def test_integrity(self):
        path = self.root / "trace"
        self.assertTrue(c.clean(self.save(path)))
        c.check(path)
        with self.assertRaises(FileExistsError):
            self.save(path)
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        for index, key, change in [(0, "scored", True), (1, "index", 9), (1, "recipe", {}),
                                   (1, "wall_ns", -1), (1, "child_cpu_us", True),
                                   (1, "outcome", "signal"), (2, "status", "PASS"),
                                   (-1, "valid_executions", 8), (-1, "valid_child_cpu_us", 10000000),
                                   (-1, "preceding_sha256", "0"*64), (-1, "unchanged", 1)]:
            alt = deepcopy(rows)
            alt[index][key] = change
            path.write_bytes(b"".join(canonical(r) + b"\n" for r in alt))
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.check(path)
        for alt in [rows[:-1], rows + rows[-1:], rows[:2]+rows[3:], [rows[0], *rows[1:4][::-1], rows[4]]]:
            path.write_bytes(b"".join(canonical(r) + b"\n" for r in alt))
            with self.assertRaises(ValueError):
                c.check(path)

    def test_outcomes(self):
        def fake(recipe, tools, work):
            data = self.good(recipe, tools, work)
            match recipe["category"]:
                case "return-type":
                    return dict(data, matched=False, observed=0)
                case "literal-limit":
                    return dict(data, matched=False, signal=6)
                case "duplicate":
                    raise subprocess.TimeoutExpired("subject", 1)
                case "truncated-branch":
                    return dict(data, input_bytes=1048577)
                case "trailing-token":
                    return dict(data, signal=6)
                case "bool-operand":
                    return data
            raise AssertionError("category")
        path = self.root / "events.gz"
        result = self.save(path, fake, 6)
        self.assertEqual((lang.FRONTEND, result), c.check(path))
        self.assertEqual(result["valid_executions"], 3)
        self.assertEqual(result["counts"], dict(match=1, disagreement=1, signal=1,
                                                timeout=1, harness_error=2))
        self.assertFalse(c.clean(result))

    def test_generators(self):
        for target in (lang.FRONTEND, lang.PROOF, lang.DECODER):
            cases = [lang.case(target, 6501, i) for i in range(128)]
            self.assertEqual(cases, [lang.case(target, 6501, i) for i in range(128)])
            self.assertGreaterEqual(len({r["category"] for r in cases}), 8)
            self.assertNotEqual(cases, [lang.case(target, 6502, i) for i in range(128)])
            if target != lang.DECODER:
                self.assertEqual({r["code"] is None for r in cases}, {True, False})

    def test_integrity_mutations(self):
        p = self.root / "never-executed"
        original = b"\x7fELF" + bytes(192) + b"KRN1" + bytes(4)
        p.write_bytes(original)
        for index in range(24):
            recipe = lang.case(lang.DECODER, 6501, index)
            altered = lang.artifact(recipe, {recipe["tool"]: p})
            self.assertEqual(altered == original, recipe["category"] == "healthy")
            self.assertEqual(p.read_bytes(), original)

    def test_bad_range(self):
        with self.assertRaises(ValueError):
            self.save(self.root / "empty", count=0)


if __name__ == "__main__":
    unittest.main()
