"""Independent controls for the finite, public numerical design."""

from fractions import Fraction
import json
from pathlib import Path
import platform
import random
import struct
import subprocess
import sys
import tempfile
import unittest

from evaluation.numeric import CATALOG, HERE, LOCK, ROOT, catalog, digest, expand, inventory
from evaluation.numeric import generate, oracle
from evaluation.numeric.__main__ import comparison
from evaluation.numeric.candidate import unsupported
from evaluation.numeric.metrics import floating


CASES = catalog()
INVENTORY = "422a4706bebffb65b1f7052b14e216df1f7302f84bd4b46c14b5be402d23f63d"


def cli(*args, code=0):
    completed = subprocess.run([sys.executable, "-B", "-m", "evaluation.numeric", *args],
                               cwd=ROOT, capture_output=True, timeout=90)
    if completed.returncode != code:
        raise AssertionError((args, completed.returncode, completed.stderr[:500], completed.stdout[:500]))
    return json.loads(completed.stdout) if completed.stdout else None


class Inputs(unittest.TestCase):
    def test_complete_inventory(self):
        result = inventory()
        self.assertEqual(digest(LOCK.read_bytes()), INVENTORY)
        self.assertEqual(result, json.loads(LOCK.read_bytes()))
        self.assertEqual(len(result["cases"]), 16)
        self.assertEqual(len({row["fixture_sha256"] for row in result["cases"]}), 16)
        self.assertEqual(sum(row["rows"] for row in result["cases"]), 856573)
        self.assertEqual([c["name"] for c in CASES if unsupported(c)],
                         ["unsigned/64", "nan", "infinity", "subnormal", "signed_zero", "rounding",
                          "large_small_cancellation"])

    def test_catalog_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog"
            path.write_bytes(CATALOG.read_bytes() + b"\n")
            with self.assertRaises(ValueError):
                catalog(path)

    def test_exhaustive_small_integer_domains(self):
        for signed, start in ((True, -128), (False, 0)):
            sequence = generate.integer_inputs(8, signed, 6601)
            for x in range(start, start + 256):
                for y in range(start, start + 256):
                    for op in range(1, 7):
                        self.assertEqual(next(sequence), (op, x, y))
            self.assertEqual(list(sequence), [(7, n) for n in range(start, start + 256)])

    def test_wider_domains_and_seed(self):
        for width in (16, 32, 64):
            for signed in (False, True):
                rows = list(generate.integer_inputs(width, signed, 6601))
                self.assertNotEqual(rows, list(generate.integer_inputs(width, signed, 6602)))
                self.assertEqual(len(rows), len(set(rows)))
                lower = -(1 << (width - 1)) if signed else 0
                upper = lower + (1 << width) - 1
                for row in ((2, lower, 1), (1, upper, 1), (4, upper, 0),
                            (5, 1, width), (6, 1, width - 1), (7, lower), (7, upper)):
                    self.assertIn(row, rows)


class Arithmetic(unittest.TestCase):
    def test_signed_boundary_and_division(self):
        for width in (8, 16, 32, 64):
            lo = -(1 << (width - 1))
            hi = -lo - 1
            checks = ((1, hi, 1, "overflow"), (2, lo, 1, "overflow"), (3, lo, -1, "overflow"),
                      (4, lo, -1, "overflow"), (4, lo, 0, "zero"), (4, -7, 3, -2), (4, 7, -3, -2),
                      (5, -1, width - 1, lo), (5, 1, width - 1, "overflow"),
                      (6, -7, 1, -4), (6, 1, -1, "shift"), (6, 1, width, "shift"),
                      (7, lo, 0, "cast"), (7, hi, 0, hi))
            for op, a, b, expected in checks:
                self.assertEqual(oracle.integer(width, True, op, a, b), expected)
            self.assertEqual(oracle.integer(width, False, 7, hi + 1), "cast")
            self.assertEqual(oracle.integer(width, False, 2, 0, 1), "overflow")
            self.assertEqual(oracle.integer(width, False, 5, 1, width - 1), hi + 1)
            with self.assertRaises(ValueError):
                oracle.integer(width, True, 1, hi + 1, 0)

    def test_clock_and_illustrative_labels(self):
        hi = 2**63 - 1
        self.assertEqual(oracle.clock(20, 10, 8, 9, 1), 3)
        self.assertEqual(oracle.clock(20, 10, hi, hi, hi), 2)
        self.assertEqual(oracle.clock(20, 10, 11, 10, 0), "clock")
        self.assertEqual(oracle.clock(10, 20, 0, 0, 0), 1)
        case = CASES[14]
        packet = expand(case)
        observed = comparison(case, packet, packet.expected)
        counts = observed["alarm_counts"]
        self.assertEqual(counts["classes"]["normal"], {"rejected": 0, "total": 1024})
        self.assertEqual(counts["valid_rare_flagged"], 4)
        self.assertEqual(counts["injected_accepted"], 2)

    def test_float_ties_special_values_and_cancellation(self):
        for bits in (32, 64):
            f = oracle.Binary(bits)
            one = f.encode(1)
            half = f.encode(Fraction(1, 2 * f.unit))
            self.assertEqual(f.operation("add", one, half), one)
            self.assertEqual(f.operation("add", one + 1, half), one + 2)
            self.assertEqual(f.operation("mul", f.sign, f.inf), f.nan)
            self.assertEqual(f.operation("div", f.sign | one, 0), f.sign | f.inf)
            self.assertEqual(f.operation("add", f.inf, f.sign | f.inf), f.nan)
            self.assertEqual(f.operation("div", 1, f.encode(2)), 0)
            self.assertEqual(f.operation("div", f.sign | 1, f.encode(2)), f.sign)
            self.assertEqual(f.operation("div", 3, f.encode(2)), 2)
            big = f.encode(4 * f.unit)
            self.assertEqual(f.evaluate("seq", big, one, big | f.sign), 0)
            self.assertEqual(f.evaluate("seq", big, big | f.sign, one), one)

    def test_finite_roundtrips_and_host_crosscheck(self):
        rng = random.Random(6603)
        for bits, fmt in ((32, ">f"), (64, ">d")):
            f = oracle.Binary(bits)
            for _ in range(256):
                raw = rng.randrange(f.inf) | (f.sign * rng.randrange(2))
                host, = struct.unpack(fmt, raw.to_bytes(bits // 8, "big"))
                self.assertEqual(f.finite(raw), Fraction.from_float(host))
                self.assertEqual(f.encode(f.finite(raw), raw == f.sign), raw)
                for op, value in (("mul", host * 0.5), ("add", host + 0.5)):
                    encoded = int.from_bytes(struct.pack(fmt, value), "big")
                    self.assertEqual(f.operation(op, raw, f.encode(Fraction(1, 2))), encoded)

    def test_external_diagnostics_and_bit_exact_check(self):
        case = CASES[11]
        packet = expand(case)
        rows = floating(packet, packet.expected)
        self.assertEqual(rows["special"], dict(matched=96, total=96))
        self.assertIsNone(rows["rows"][0]["relative"])
        altered = b"80000000" + packet.expected[8:]
        delta = comparison(case, packet, altered)
        self.assertEqual(delta["public_control"], "mismatch")
        self.assertEqual(delta["external_floating"]["rows"][0]["ulp"], 0)
        self.assertFalse(delta["external_floating"]["rows"][0]["same_bits"])
        rounding = expand(CASES[12])
        first = floating(rounding, rounding.expected)["rows"][0]
        self.assertNotEqual(first["absolute"], "0")
        self.assertEqual(first["ulp"], 0)


class Runner(unittest.TestCase):
    def test_reply_validation(self):
        case = CASES[-1]["id"]
        with tempfile.TemporaryDirectory() as tmp:
            inputs, outputs = Path(tmp) / "inputs", Path(tmp) / "outputs"
            outputs.mkdir()
            cli("--case", case, "--emit", inputs)
            cli("--case", case, "--check", outputs, code=2)
            expected = (inputs / f"{case}.expected").read_bytes()
            path = outputs / f"{case}.out"
            path.write_bytes(expected)
            report = cli("--case", case, "--check", outputs)
            self.assertEqual(report["observed_rows_matching"], 84)
            self.assertEqual(report["acceptance_status"], "NOT_RUN")
            for bad in (expected[:-1], expected + b"x", b"z" + expected[1:]):
                path.write_bytes(bad)
                report = cli("--case", case, "--check", outputs, code=1)
                self.assertEqual(report["cases"][0]["public_control"], "mismatch")
            (outputs / "extra").touch()
            cli("--case", case, "--check", outputs, code=2)

    @unittest.skipUnless(platform.machine() == "x86_64" and (ROOT / "kern").is_file(), "make kern first")
    def test_native_failstop_and_blocked_cases(self):
        report = cli("--kern", ROOT / "kern", "--case", "BS-NUM-0008", "--case", "BS-NUM-0009", code=3)
        signed, nan = report["cases"]
        self.assertEqual(signed["public_control"], "matched")
        self.assertEqual(sum(row["exit"] == 2 for row in signed["direct_probes"]), 8)
        self.assertEqual(nan["status"], "BLOCKED")
        self.assertNotIn("matched_rows", nan)

    def test_historical_receipts_have_no_gate_status(self):
        for arch in ("x86_64", "aarch64-qemu"):
            report = json.loads((HERE / f"development-{arch}.json").read_bytes())
            self.assertEqual(report["inventory_sha256"], INVENTORY)
            self.assertEqual(report["acceptance_status"], "NOT_RUN")
            self.assertFalse(report["scored"])
            self.assertFalse(report["all_templates_supported"])
            self.assertEqual(report["blocked_kern_templates"], 7)
            self.assertEqual(report["observed_rows_matching"], 847208)
            for entry in report["cases"]:
                if entry["status"] == "BLOCKED":
                    self.assertEqual(entry["public_control"], "blocked")
                    self.assertNotIn("observed_sha256", entry)


if __name__ == "__main__":
    unittest.main()
