"""Check denominators, failure accounting and non-vacuous synthetic controls."""
import math
from pathlib import Path
import subprocess
import sys
import unittest

from campaign import HANDLERS, plans, run
from extremes import MAX, MIN, interval, oracle, reduce_text
from observe import Collector, Observation, OUTCOMES, classify, digest, encode
from records import artifact, accepts, IDENTITY
from storage import (INITIAL, SECOND, WRITES, checkpoints, crash_image, lengths, recover,
                     variant_count, variants)
from workflows import Adapter, MODES, PREVIOUS, copy


class Contract(unittest.TestCase):
    def test_schedule_binding(self):
        current = plans()
        self.assertEqual(set(HANDLERS), {spec["profile_id"] for spec in current["profiles"]})
        signed = digest(encode(current))
        self.assertEqual(signed, digest(encode(plans())))
        current["profiles"][0]["planned_trials"] -= 1
        self.assertNotEqual(signed, digest(encode(current)))
        result = subprocess.run([sys.executable, Path(__file__).with_name("campaign.py"),
                                 "control", "--expect-plan", "0" * 64], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")

    def test_classification(self):
        scenarios = [Observation(True, True), Observation(True, True, restored=True),
                     Observation(False, False, detected=True), Observation(True, False),
                     Observation(False, False, timeout=True), Observation(False, False, failed=True),
                     Observation(True, True, activated=False)]
        self.assertEqual([classify(o) for o in scenarios], list(OUTCOMES))
        self.assertEqual(classify(Observation(True, True, contract=False)), "SILENT_WRONG_SUCCESS")
        self.assertEqual(classify(Observation(False, False)), "HARNESS_FAILURE")

    def test_fail_closed(self):
        for bad in (Observation(False, False, detected=True), Observation(True, False),
                    Observation(True, True, activated=False), Observation(True, True, timeout=True)):
            c = Collector(dict(profile_id="FLT-001", planned_trials=1, healthy_controls=1,
                               injection="fault_injection", fixture_digest="sample",
                               per_trial_deadline_ns=10**9))
            c.trial("ok", lambda: (Observation(True, True), None), healthy=True)
            c.trial("trial", lambda: (bad, None), require_recovery=True)
            self.assertFalse(c.report()["control_conforms"])
            self.assertEqual(c.missing_recovery, 1)
        c = Collector(plans(["FLT-003"])["profiles"][0])
        c.trial("missing", lambda: 1 / 0)
        self.assertEqual(c.outcomes["HARNESS_FAILURE"], 1)
        self.assertFalse(c.report()["control_conforms"])

    def test_short_io_and_failed_suffix(self):
        one = Adapter(["read", "write", "sync"], (1, "short:2", MODES[0]))
        self.assertTrue(copy(one)[0])
        self.assertEqual(one.trace[:2], [("read", 5, "short:2"), ("read", 3, "OK")])
        persistent = Adapter(["read", "write", "sync"], (2, "short:4", MODES[1]))
        self.assertEqual(copy(persistent), (False, PREVIOUS))
        self.assertEqual(persistent.trace[-1], ("write", 1, "EIO"))
        for mode, expected in zip(MODES, ["OK", "ENOMEM"]):
            probe = Adapter(["allocate"], (2, "ENOMEM", mode))
            self.assertEqual(copy(probe), (False, PREVIOUS))
            self.assertEqual(probe.trace[-1], ("allocate", 2, expected))

    def test_pending_write_schedule(self):
        self.assertEqual(lengths(1), [0, 1])
        self.assertEqual(lengths(2), [0, 1, 2])
        self.assertEqual(lengths(64), [0, 1, 32, 63, 64])
        for bad in [0, 65]:
            with self.assertRaises(ValueError):
                lengths(bad)
        with self.assertRaises(ValueError):
            variant_count(WRITES * 2)
        self.assertEqual(variant_count(WRITES), 7889)
        self.assertEqual(len(set(variants(WRITES))), 7889)
        a = crash_image(INITIAL, WRITES, [64] * 4, range(4))
        b = crash_image(INITIAL, WRITES, [64] * 4, reversed(range(4)))
        self.assertNotEqual(a, b)
        self.assertEqual(a[168:], SECOND)
        end = list(checkpoints())[-1]
        self.assertTrue(end.acknowledged)
        self.assertFalse(end.pending)
        self.assertEqual(recover(end.stable, Adapter())[0], SECOND)

    def test_existing_valid_wrong_binding(self):
        original = artifact("proof", IDENTITY)
        self.assertTrue(accepts(original, "proof"))
        for field in IDENTITY:
            stale = artifact("proof", {**IDENTITY, field: "stale"})
            self.assertFalse(accepts(stale, "proof"))
        self.assertFalse(accepts(original, "object"))

    def test_extreme_oracle(self):
        self.assertEqual(reduce_text(str(MIN).encode()), (1, MIN, MIN, MIN))
        self.assertEqual(reduce_text(str(MAX).encode()), (1, MAX, MAX, MAX))
        for item in (f"{MAX},1,-1".encode(), b"+1", b"-0", b"1," * 64 + b"0"):
            self.assertIsNone(reduce_text(item))
            self.assertIsNone(oracle(item))
        for denominator in (64, 128):
            (low, high), power = interval(denominator)
            self.assertLess(low, 10000 / denominator)
            self.assertGreater(high, 10000 / denominator)
            self.assertGreaterEqual(power, .90)

    def test_all_control_observations(self):
        expected = [33280, math.comb(512, 2), 6, 48, 16872, 1050, 10920, 20028]
        result = list(run(plans()))
        self.assertEqual([row["attempted"] for row in result], expected)
        for row in result:
            self.assertFalse(row["candidate_scored"])
            self.assertEqual(row["status"], "NOT_RUN")
            self.assertTrue(row["control_conforms"], row)
            self.assertEqual(row["attempted"], row["activated"])
            self.assertEqual(sum(row["outcomes"].values()), row["attempted"])
            self.assertEqual(row["healthy_correct"], row["healthy_attempted"])
            self.assertEqual(row["outcomes"]["SILENT_WRONG_SUCCESS"], 0)
        self.assertEqual(result[0]["exact_required_recoveries"], 33280)
        self.assertEqual(result[1]["outcomes"]["CORRECTED_OR_RECOVERED"], 4 * math.comb(128, 2))
        self.assertEqual(result[1]["outcomes"]["DETECTED_FAILURE"], 6 * 128 * 128)
        self.assertEqual(result[6]["outcomes"]["DETECTED_FAILURE"], expected[6])
        self.assertEqual(result[7]["activated_injections"], 0)
        self.assertEqual(result[7]["input_variants"], 20028)
        for check in result[7]["notes"]["statistical_checks"].values():
            self.assertTrue(check["within_interval"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
