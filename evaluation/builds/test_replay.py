"""Regression tests for the bootstrap source archive behind the site."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from evaluation.builds import archive, identities, prior_compiler, replay


class Replay(unittest.TestCase):
    def test_changed_archive_rejected_before_staging(self):
        self.assertEqual(archive.ARCHIVED.keys(), archive.PINS.keys())
        for name in archive.ARCHIVED:
            with self.subTest(name=name):
                data = archive.recorded_input(name)
                with patch.object(archive, "read", return_value=data + b"\n"):
                    with self.assertRaisesRegex(ValueError, "archived source changed"):
                        archive.recorded_input(name)

    def test_digest_before_decompression(self):
        with patch.object(Path, "read_bytes", return_value=b"truncated"):
            with self.assertRaisesRegex(ValueError, "snapshot changed"):
                prior_compiler.startup_sources()

    def test_identity_links(self):
        for name in prior_compiler.CROSS:
            self.assertEqual(identities.pinned(name)["recorded"], identities.recorded(name))
        with patch.object(identities, "recorded", return_value="0"*64):
            with self.assertRaisesRegex(ValueError, "recorded compiler changed"):
                identities.pinned("tails")
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "identity file changed"):
                identities.pinned("tails")

    def test_original_tree_and_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            replay.stage(root)
            cmd = [sys.executable, "-B", "-E", "-c",
                   "from evaluation.builds import checked; print(len(checked()[1]))"]
            result = subprocess.run(cmd, cwd=root, check=True, capture_output=True, timeout=30)
            self.assertEqual(result.stdout, b"80\n")
            path = root / "src/expr.s"
            path.write_bytes(path.read_bytes() + b"\n")
            result = subprocess.run(cmd, cwd=root, capture_output=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"stale plans", result.stderr)
