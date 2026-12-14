"""Read the public JSON protocol as an editor would."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class Editor(unittest.TestCase):
    def query(self, path, *options, arch="x86_64", warning=False):
        command = ["./kern-cross", "symbols", path, "--target", arch, *options]
        result = subprocess.run(command, timeout=20, capture_output=True, check=True)
        if warning:
            self.assertEqual(json.loads(result.stderr)["code"], "W01")
        else:
            self.assertEqual(result.stderr, b"")
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertTrue(rows)
        sources = {}
        seen = set()
        for row in rows:
            name = row["path"].encode("latin1")
            if name not in sources:
                sources[name] = Path(os.fsdecode(name)).read_bytes()
            data, pos, token = sources[name], row["byte"], row["name"].encode()
            self.assertEqual(data[pos:pos+len(token)], token, row)
            self.assertEqual(data.count(b"\n", 0, pos) + 1, row["line"], row)
            self.assertNotIn((name, pos), seen)
            seen.add((name, pos))
            if row["frame"] is not None:
                self.assertTrue(row["owner"])
                self.assertEqual(row["frame"] % 8, 0)
            if row["offset"] is not None:
                self.assertIn(row["kind"], {"fn", "proc", "raw fn"})
                self.assertGreaterEqual(row["offset"], 176)
        return {(r["owner"], r["name"]): r for r in rows}

    def test_pure(self):
        for arch in ("x86_64", "aarch64"):
            rows = self.query("examples/clamp.kn", "--laws", "examples/laws.kn", arch=arch)
            self.assertEqual(rows[None, "clamp"]["count"], 3)
            self.assertEqual([rows["clamp", p]["frame"] for p in ("x", "lo", "hi")], [32, 24, 16])
            self.assertEqual(rows[None, "outside"]["kind"], "never")
            self.assertIsNone(rows["stable", "x"]["frame"])
            self.assertEqual(self.query("examples/sum.kn", arch=arch)["sum", "n"]["type"], "u8")
            self.assertEqual(self.query("examples/sensors.kn", arch=arch)["main", "m"]["kind"], "keep")
            self.assertEqual(self.query("examples/array.kn", arch=arch)["main", "b"]["count"], 4)
        self.assertEqual(self.query("examples/math.kn")[None, "square"]["type"], "int")
        self.assertEqual(self.query("examples/raw.kn", "--raw", warning=True)[None, "main"]["kind"], "raw fn")

    def test_patterns(self):
        for arch in ("x86_64", "aarch64"):
            rows = self.query("examples/shipment.kn", "--strict", "--laws", "examples/shipment.laws.kn", arch=arch)
            self.assertEqual(rows[None, "Phase"]["kind"], "enum")
            self.assertEqual(rows[None, "Phase"]["count"], 4)
            self.assertEqual(rows["Phase", "Sent"]["kind"], "variant")
            for key in (("Phase", "Sent"), (None, "step"), ("step", "p")):
                self.assertEqual(rows[key]["type"], "Phase")
            for key in (("Event", "Pack"), ("main", "first"), ("step", "e"), ("terminal", "e")):
                self.assertEqual(rows[key]["type"], "Event")

    def test_ghost_and_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / os.fsdecode(b'a\xff"\n.kn')
            path.write_bytes(b"fn main(p) ens {let expected=p; out==expected} = p\n")
            rows = self.query(path)
            self.assertIsNone(rows["main", "expected"]["frame"])
            self.assertEqual(rows["main", "expected"]["type"], "int")
            self.assertIsNone(rows["main", "p"]["frame"])
            self.assertEqual(rows["main", "p"]["register"], "rax")
            arm = self.query(path, arch="aarch64")
            self.assertEqual(arm["main", "p"]["frame"], 16)
            self.assertIsNone(arm["main", "p"]["register"])

    def test_failed_check_never_publishes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wrong.kn"
            for bad in ("law nope(x) = main(x) != x", "fn unused(x) = 0", "fn missing("):
                path.write_text("fn main(p) = p\n" + bad + "\n")
                result = subprocess.run(["./kern", "symbols", path], timeout=15, capture_output=True)
                self.assertGreater(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                message = json.loads(result.stderr)
                self.assertEqual(message["level"], "error")
                self.assertEqual(message["path"], str(path))

    def test_tasks(self):
        for arch in ("x86_64", "aarch64"):
            for utility in ("lgrep", "lls", "lfind", "lfetch"):
                flags = ["--io"] + ({"lfetch": ["--net"], "lfind": ["--workers"], "lgrep": ["--workers"]}.get(utility, []))
                rows = self.query(f"utilities/{utility}.kn", *flags, arch=arch)
                self.assertEqual(rows[None, "main"]["kind"], "proc")
                if utility == "lfetch":
                    self.assertEqual(rows[None, "charge"]["kind"], "fn")
                    self.assertEqual(rows[None, "overspend"]["kind"], "never")
                if utility == "lgrep":
                    self.assertEqual(rows[None, "record"]["type"], "u8")
                    self.assertEqual(rows[None, "starts"]["count"], 4097)


if __name__ == "__main__":
    unittest.main()
