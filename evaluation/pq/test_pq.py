"""Regression tests for the evaluator. No network access."""
from pathlib import Path
import resource
import struct
import tempfile
import unittest
from unittest.mock import patch

import check


class ProviderChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.root = Path(work.name)
        cls.probe = check.build(cls.root)

    def test_parameter_inventory(self):
        cases, names = check.inventory()
        self.assertEqual(len(cases), 25)
        self.assertEqual(len(names), 18)
        self.assertEqual(check.digest(check.LOCK.read_bytes()), check.LOCK_HASH)

    def test_wrong_version(self):
        with patch.object(check, "command", return_value="OpenSSL alternative"):
            with self.assertRaisesRegex(ValueError, "wrong OpenSSL version"):
                check.provider()

    def test_changed_acvp_input(self):
        path = self.root / "modified.json"
        path.write_text('{"n":1}')
        pin = dict(bytes=7, sha256=check.digest(b'{"n":0}'))
        with self.assertRaisesRegex(ValueError, "changed vector file"):
            check.read_file(self.root, path.name, pin, "", False)

    def test_malformed_frames(self):
        for data in [b"", struct.pack("<I", 2000), struct.pack("<III", 1, 1, 70000)]:
            with self.assertRaises(RuntimeError):
                check.command([self.probe, "vectors", "ML-KEM-512"], data)

    def test_release_policy(self):
        # Synthetic framing checks. The full runner takes an actual compiled ELF.
        data = check.field(b"\x7fELF" + bytes(32))
        for name in ["ML-DSA-44", "SLH-DSA-SHA2-128f"]:
            with self.assertRaisesRegex(RuntimeError, "wrong release algorithm"):
                check.command([self.probe, "artifact", name], data)
        self.assertEqual(check.command([self.probe, "artifact", "ML-DSA-65"], data), "")

    @unittest.skipUnless((check.CACHE / "ML-KEM-keyGen-FIPS203/prompt.json").exists(),
                         "public ACVP data not fetched")
    def test_known_answers_and_corrupted_control(self):
        groups, skipped = check.vectors(False)
        self.assertEqual(sum(len(items) for items in groups.values()), 648)
        self.assertEqual(sum(skipped.values()), 471)
        frame = next(f for label, f in groups["ML-KEM-512"] if "keyGen" in label)
        # Modify a byte in the expected expanded private key of a public test vector.
        altered = bytearray(frame)
        altered[-5] ^= 1
        prefix = struct.pack("<I", 1)
        command = [self.probe, "vectors", "ML-KEM-512"]
        self.assertEqual(check.command(command, prefix + frame), "1")
        with self.assertRaisesRegex(RuntimeError, "key generation mismatch"):
            check.command(command, prefix + altered)


if __name__ == "__main__":
    unittest.main(verbosity=2)
