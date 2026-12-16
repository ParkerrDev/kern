"""Test stored tables through the public forms command."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from forms import storage, table

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "forms/examples/panel.kn"


def command(*args, ok=True):
    reply = subprocess.run([sys.executable, "-B", "-m", "forms", *args], cwd=ROOT,
                           capture_output=True, timeout=10, check=False)
    if ok and reply.returncode == 0:
        return reply.stdout
    if not ok and reply.returncode == 1 and not reply.stdout:
        return json.loads(reply.stderr)["error"]
    raise AssertionError((args, reply.returncode, reply.stderr))


class Persistence(unittest.TestCase):
    def test_source_aliases(self):
        for name in ("sales", "total", "prices", "outline", "panel", "trace"):
            with self.subTest(asset=name):
                self.assertEqual(command("export", EXAMPLE, name, "slop"),
                                 command("export", EXAMPLE, name, "kern"))
        with TemporaryDirectory() as tmp:
            mesh = Path(tmp) / "panel.obj"
            mesh.write_bytes(command("export", EXAMPLE, "panel", "obj"))
            for spelling in ("metallang", "slop", "kern"):
                self.assertEqual(command("import-obj", mesh, "--format", spelling),
                                 command("import-obj", mesh))

    def test_export_and_query(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "sales.ktb"
            file.write_bytes(command("export", EXAMPLE, "sales", "ktb"))
            self.assertEqual(command("query", file), command("export", EXAMPLE, "sales", "kern"))
            for spelling in ("metallang", "slop", "kern"):
                self.assertEqual(command("query", file, "--format", spelling), command("query", file))
            result = command("query", file, "data ?region=north sum(qty)", "--format", "ktb")
            self.assertEqual(result, command("export", EXAMPLE, "total", "ktb"))
            file.write_bytes(result)
            self.assertEqual(command("query", file, "--format", "json"), b'[{"sum_qty":10}]')
            self.assertEqual(command("query", file, "--format", "csv"), b"sum_qty\r\n10\r\n")

    def test_reject_before_output(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "table.ktb"
            original = storage.encode(table.parse("id text\n1 ~\n2 \"東京\""))
            file.write_bytes(original)
            self.assertEqual(command("query", file, "data ?text=~ id"), b"id\n1")
            self.assertIn("table", command("query", file, "unknown *", ok=False))
            self.assertIn("icon", command("export", EXAMPLE, "outline", "ktb", ok=False))
            damaged = bytearray(original)
            damaged[-5] ^= 1
            file.write_bytes(damaged)
            self.assertIn("checksum", command("query", file, "--format", "csv", ok=False))


if __name__ == "__main__":
    unittest.main()
