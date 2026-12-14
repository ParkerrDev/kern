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


def recorded_source(row):
    # Both scalar and unsigned trials predate the compact anomaly program.
    if row["id"] == "BS-NUM-0015" and row["source"] == "examples/anomaly.kn":
        return (ROOT/"bench/compact/anomaly.original.kn").read_bytes()
    return (ROOT/row["source"]).read_bytes()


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
        self.assertEqual([c["name"] for c in CASES if unsupported(c)], [])
        self.assertIsNotNone(unsupported({"name":"unknown","parameters":{"scenario":"unknown"}}))
        self.assertEqual([c["name"] for c in CASES[8:14]],
                         ["nan", "infinity", "subnormal", "signed_zero", "rounding",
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
    def test_native_failstop_and_nan(self):
        report = cli("--kern", ROOT / "kern", "--case", "BS-NUM-0008", "--case", "BS-NUM-0009")
        signed, nan = report["cases"]
        self.assertEqual(signed["public_control"], "matched")
        self.assertEqual(sum(row["exit"] == 2 for row in signed["direct_probes"]), 8)
        self.assertEqual(nan["status"], "NOT_RUN")
        self.assertEqual(nan["public_control"], "matched")
        self.assertEqual(nan["floating"]["special"], {"total":48,"matched":48})
        self.assertEqual(nan["matched_rows"],48)

    def test_native_scalar_receipts(self):
        for arch in ("x86_64","aarch64-qemu"):
            report = json.loads((HERE / f"scalars-{arch}.json").read_bytes())
            latest = json.loads((HERE / f"registers-{arch}.json").read_bytes())
            self.assertRegex(latest["candidate"]["compiler_sha256"], r"^[0-9a-f]{64}$")
            prior = dict(report, candidate=dict(report["candidate"],
                                                compiler_sha256=latest["candidate"]["compiler_sha256"]))
            self.assertEqual(latest, prior)
            calls = json.loads((HERE / f"calls-{arch}.json").read_bytes())
            self.assertRegex(calls["candidate"]["compiler_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(calls, dict(latest, candidate=dict(latest["candidate"],
                                         compiler_sha256=calls["candidate"]["compiler_sha256"])))
            axioms = json.loads((HERE / f"axioms-{arch}.json").read_bytes())
            self.assertRegex(axioms["candidate"]["compiler_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(axioms, dict(calls, candidate=dict(calls["candidate"],
                                          compiler_sha256=axioms["candidate"]["compiler_sha256"])))
            session = json.loads((HERE / f"session-{arch}.json").read_bytes())
            self.assertRegex(session["candidate"]["compiler_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(session, dict(axioms, candidate=dict(axioms["candidate"],
                                            compiler_sha256=session["candidate"]["compiler_sha256"])))
            layouts = json.loads((HERE / f"layouts-{arch}.json").read_bytes())
            self.assertRegex(layouts["candidate"]["compiler_sha256"], r"^[0-9a-f]{64}$")
            self.assertEqual(layouts, dict(session, candidate=dict(session["candidate"],
                                            compiler_sha256=layouts["candidate"]["compiler_sha256"])))
            rotation = json.loads((HERE / f"rotation-{arch}.json").read_bytes())
            self.assertRegex(rotation["candidate"]["compiler_sha256"], r"^[0-9a-f]{64}$")
            expected = dict(layouts, candidate=rotation["candidate"], cases=rotation["cases"])
            self.assertEqual(rotation, expected)
            self.assertEqual(rotation["candidate"], dict(layouts["candidate"],
                             compiler_sha256=rotation["candidate"]["compiler_sha256"]))
            for old, new in zip(layouts["cases"], rotation["cases"], strict=True):
                self.assertRegex(new["executable_sha256"], r"^[0-9a-f]{64}$")
                self.assertEqual(new, dict(old, executable_sha256=new["executable_sha256"]))
            optimized = json.loads((HERE / f"optimized-{arch}.json").read_bytes())
            prior = optimized
            for revision in ("vector", "stream", "induction", "scan", "seq", "pool", "slices", "maps", "decimal", "fields", "seek", "gather"):
                observed = json.loads((HERE / f"{revision}-{arch}.json").read_bytes())
                changed = dict(prior["candidate"], compiler_sha256=observed["candidate"]["compiler_sha256"])
                self.assertEqual(observed, dict(prior, candidate=changed))
                prior = observed
            probe = json.loads((HERE / f"probe-{arch}.json").read_bytes())
            cross = "50a4724a9b61aa085762a94c19774a871959f27dca39330691f096e29f2b8a4c"
            cases = [dict(case) for case in prior["cases"]]
            if arch == "aarch64-qemu":
                # writehex now emits LSR #4. Pin both executable images and the
                # six shared templates. Every reply and all other fields must match.
                affected = [case for case in cases if case["source"] == "evaluation/numeric/floating.kn"]
                self.assertEqual([case["id"] for case in affected],
                                 [f"BS-NUM-{i:04d}" for i in range(9, 15)])
                for case in affected:
                    self.assertEqual(case["executable_sha256"],
                                     "decb5dcaa43e5970784e6af49f9acb9bf4f86c35daab6d23900f56a25cfcd1d7")
                    case["executable_sha256"] = "3b41c25f711c9fd46879629df4d6a1ab57c324db993e51a1f1db7ad535691c08"
            expected = dict(prior["candidate"], compiler_sha256=cross)
            self.assertEqual(probe, dict(prior, candidate=expected, cases=cases))
            lanes = json.loads((HERE / f"lanes-{arch}.json").read_bytes())
            compiler = "94d9a90b698e359d49f634267a47d5842707fb5cd7e44e65978f6e5df15df3dc"
            self.assertEqual(lanes, dict(probe, candidate=dict(expected, compiler_sha256=compiler)))
            owed = json.loads((HERE / f"owed-{arch}.json").read_bytes())
            compiler = "ad8691f6271b992c735b518c0340e65de45409a8b4e07d37cdd6c45805fd7283"
            self.assertEqual(owed, dict(lanes, candidate=dict(expected, compiler_sha256=compiler)))
            radix = json.loads((HERE / f"radix-{arch}.json").read_bytes())
            compiler = "cae072107605ce91a7badb6bec5003b7ee30c886f45786fb0fde40e937fa330d"
            self.assertEqual(radix, dict(owed, candidate=dict(expected, compiler_sha256=compiler)))
            lex = json.loads((HERE / f"lex-{arch}.json").read_bytes())
            compiler = "88d67d8afb99bba0d093a077061309483b29e43d228a103eb90ac1359b0700ce"
            self.assertEqual(lex, dict(radix, candidate=dict(expected, compiler_sha256=compiler)))
            bits = json.loads((HERE / f"bits-{arch}.json").read_bytes())
            compiler = "a6640f0540dc5dbc9c28f1dc6ba2048e5a0b406e3b2405f60d49c4b505fcf5c5"
            self.assertEqual(bits, dict(lex, candidate=dict(expected, compiler_sha256=compiler)))
            order = json.loads((HERE / f"order-{arch}.json").read_bytes())
            compiler = "9185479085c638e8eb5068d88c01e9854caa6a1ba00f633251e9ed6713e2b9a4"
            self.assertEqual(order, dict(bits, candidate=dict(expected, compiler_sha256=compiler)))
            edges = json.loads((HERE / f"edges-{arch}.json").read_bytes())
            compiler = "f13bd24f49b86f3fbd547c225a4434e35526fb96a4a397729611e9dd4daaf43b"
            self.assertEqual(edges, dict(order, candidate=dict(expected, compiler_sha256=compiler)))
            names = json.loads((HERE / f"names-{arch}.json").read_bytes())
            compiler = "9c0ea996581ff285e221b5b1de12b5fc35df788ddef2f05fb2db78efdb5945e0"
            self.assertEqual(names, dict(edges, candidate=dict(expected, compiler_sha256=compiler)))
            tails = json.loads((HERE / f"tails-{arch}.json").read_bytes())
            compiler = "a6cee9db492834bbb350805dc2b407b0e3438a21212e710e33a89bb56820c820"
            self.assertEqual(tails, dict(names, candidate=dict(expected, compiler_sha256=compiler)))
            candidate = dict(rotation["candidate"], compiler_sha256=optimized["candidate"]["compiler_sha256"])
            harness = {f:digest((HERE/f).read_bytes()) for f in ("candidate.py","__main__.py","metrics.py")}
            self.assertEqual(optimized, dict(rotation, candidate=candidate, cases=optimized["cases"], harness=harness))
            for old, new in zip(rotation["cases"], optimized["cases"], strict=True):
                if "--io" in old["flags"]:
                    self.assertRegex(new["executable_sha256"], r"^[0-9a-f]{64}$")
                    self.assertNotEqual(old["executable_sha256"], new["executable_sha256"])
                    old = dict(old, flags=[*old["flags"], "--opt"], executable_sha256=new["executable_sha256"])
                self.assertEqual(new, old)
            previous = json.loads((HERE / f"words-{arch}.json").read_bytes())
            self.assertEqual(report["inventory_sha256"], INVENTORY)
            self.assertEqual(report["acceptance_status"], "NOT_RUN")
            self.assertIs(report["scored"],False)
            self.assertEqual(report["candidate"]["target"],arch.split("-")[0])
            self.assertEqual(report["candidate"]["execution"],"local" if arch=="x86_64" else "QEMU supplemental")
            self.assertEqual(report["excluded"],[])
            self.assertTrue(report["all_templates_supported"])
            self.assertEqual(report["blocked_kern_templates"],0)
            self.assertEqual(report["observed_rows_matching"],856573)
            self.assertEqual(report["harness"], {f:digest(((HERE if f == "metrics.py" else HERE/"history/rotation")/f).read_bytes())
                                                 for f in ("candidate.py","__main__.py","metrics.py")})
            for old,row,case in zip(previous["cases"],report["cases"],CASES,strict=True):
                self.assertEqual(row["id"],case["id"])
                self.assertEqual(row["status"],"NOT_RUN")
                self.assertEqual(row["public_control"],"matched")
                self.assertEqual(row["matched_rows"], row["rows"])
                self.assertEqual(row["source_sha256"],digest(recorded_source(row)))
                self.assertEqual(row["fixture_sha256"],old["fixture_sha256"])
                if "observed_sha256" in old:
                    self.assertEqual(row["observed_sha256"],old["observed_sha256"])
                    self.assertEqual(row.get("direct_probes"),old.get("direct_probes"))
                    continue
                fixture = expand(case)
                self.assertEqual(row["source"],"evaluation/numeric/floating.kn")
                self.assertEqual(row["observed_sha256"],digest(fixture.expected))
                self.assertEqual(row["floating"],floating(fixture,fixture.expected))
                self.assertTrue(all(r["same_bits"] and r["ulp"] in (0,None) for r in row["floating"]["rows"]))
                self.assertFalse(row["contraction"])

    def test_unsigned_replies(self):
        for arch in ("x86_64","aarch64-qemu"):
            current = json.loads((HERE / f"words-{arch}.json").read_bytes())
            previous = json.loads((HERE / f"development-{arch}.json").read_bytes())
            self.assertEqual(current["inventory_sha256"], INVENTORY)
            self.assertEqual(current["acceptance_status"], "NOT_RUN")
            self.assertFalse(current["scored"])
            self.assertFalse(current["all_templates_supported"])
            self.assertEqual(current["blocked_kern_templates"], 6)
            self.assertEqual(current["observed_rows_matching"], 856185)
            self.assertEqual(current["excluded"], [])
            for old,row,case in zip(previous["cases"],current["cases"],CASES,strict=True):
                self.assertEqual(row["id"], case["id"])
                self.assertEqual(row["fixture_sha256"],old["fixture_sha256"])
                if case in CASES[8:14]:
                    self.assertEqual(row["public_control"],"blocked")
                    self.assertNotIn("observed_sha256",row)
                    continue
                self.assertEqual(row["public_control"],"matched")
                self.assertEqual(row["matched_rows"],row["rows"])
                self.assertEqual(row["observed_sha256"],digest(expand(case).expected))
                self.assertEqual(row["source_sha256"],digest(recorded_source(row)))
                if "observed_sha256" in old:
                    self.assertEqual(row["observed_sha256"],old["observed_sha256"])
                else:
                    self.assertEqual(row["name"],"unsigned/64")
                    self.assertEqual(row["native_cast"],"u64 to i64")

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
