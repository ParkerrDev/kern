"""Exercise maps produced by the real compiler and diagnostic framing."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest


def run(*args, ok=True, **kw):
    p = subprocess.run(args, capture_output=True, timeout=15, **kw)
    if (p.returncode == 0) != ok or p.returncode < 0:
        raise AssertionError(p)
    return p


class Debug(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory(dir="build")
        self.addCleanup(root.cleanup)
        self.out = Path(root.name) / "program"
        self.side = self.out.with_suffix(".kmap")

    def test_location(self):
        cases = [("examples/clamp.kn", ["--laws", "examples/laws.kn"]),
                 ("utilities/lgrep.kn", ["--io", "--workers"]), ("utilities/lls.kn", ["--io"]),
                 ("utilities/lfind.kn", ["--io", "--workers"]), ("utilities/lfetch.kn", ["--io", "--net"])]
        for src, options in cases:
            for target in ["x86_64", "aarch64"]:
                with self.subTest(file=src, target=target):
                    args = ["./kern-cross", "build", src, "--target", target, *options]
                    run(*args, "-o", self.out, "--map")
                    unmapped = self.out.with_suffix(".plain")
                    run(*args, "-o", unmapped)
                    self.assertEqual(unmapped.read_bytes(), self.out.read_bytes())
                    data = self.side.read_bytes()
                    self.assertEqual(data[:8], b"KMAP0001")
                    rows = list(struct.iter_unpack("<QQ", data[48:-8]))
                    self.assertGreater(len(rows), 2)
                    self.assertEqual(rows[-1][1], 0)
                    self.assertTrue(all(a[0] < b[0] for a, b in zip(rows, rows[1:])))
                    lines = Path(src).read_bytes().splitlines()
                    command = ["build/kern-locate", src, self.side, self.out]
                    run(*command, str(rows[0][0]-1), ok=False)
                    run(*command, str(rows[-1][0]), ok=False)
                    if "clamp" in src:
                        self.assertEqual([r[1] for r in rows], [1, 5, 0])
                    else:
                        first = next(i for i, s in enumerate(lines, 1) if s.lstrip().startswith(b"proc "))
                        expected = [i for i, s in enumerate(lines, 1) if s.startswith(b"fn ")]
                        # A table also reserves function slots before task_parse.
                        # Its data has no executable source row of its own.
                        if expected or any(s.startswith(b"table ") for s in lines):
                            expected.append(next(i for i, s in enumerate(lines, 1)
                                                 if s.startswith((b"task ", b"task("))))
                        expected.append(first)
                        self.assertEqual([r[1] for r in rows[:len(expected)]], expected)
                    for i in (0, 1, len(rows)//2, len(rows)-2):
                        start, line = rows[i]
                        for pos in (str(start), hex(rows[i+1][0]-1)):
                            reply = run(*command, pos).stdout
                            prefix = f"{src}:{line}\n".encode()
                            self.assertEqual(reply, prefix+lines[line-1]+b"\n")

    def test_sidecar_never_overwrites_source(self):
        self.side.write_text("fn main()=123\n")
        args = ["./kern", "--json", "build", self.side, "-o", self.out, "--map"]
        self.assertEqual(json.loads(run(*args, ok=False).stderr)["code"], "E07")
        self.assertEqual(self.side.read_text(), "fn main()=123\n")
        self.assertFalse(self.out.exists())
        self.side.unlink()
        self.side.hardlink_to("examples/laws.kn")
        args = ["./kern", "build", "examples/clamp.kn", "--laws", "examples/laws.kn"]
        self.assertIn(b"E07", run(*args, "-o", self.out, "--map", ok=False).stderr)
        self.assertFalse(self.out.exists())

    def test_failed_check_keeps_old_artifacts(self):
        self.side.write_bytes(b"map")
        self.out.write_bytes(b"old")
        src = self.out.with_suffix(".kn")
        src.write_text("fn main()=0\nnever impossible()=main()==0\n")
        result = run("./kern", "--json", "build", src, "--map", "-o", self.out, ok=False)
        self.assertEqual(json.loads(result.stderr)["code"], "E35")
        self.assertEqual(self.out.read_bytes(), b"old")
        self.assertEqual(self.side.read_bytes(), b"map")

    def test_model_and_paths(self):
        path = os.fsencode(self.out) + b'\x08\\"\n\xff\t'
        with open(path, "wb") as stream:
            stream.write(b"# overflow\nfn main(x)=x+1\n")
        p = run("./kern", "check", path, "--json", ok=False)
        self.assertFalse(p.stdout)
        self.assertEqual(len(p.stderr.splitlines()), 1)
        d = json.loads(p.stderr)
        self.assertEqual(d["path"].encode("latin1"), path)
        self.assertEqual((d["code"], d["line"], d["level"]), ("E30", 2, "error"))
        self.assertIn("9223372036854775807", d["model"])
        large = b"q" * 16000
        d = json.loads(run("./kern", "--json", "check", large, ok=False).stderr)
        self.assertEqual(d["path"].encode(), large)
        self.assertEqual(d["code"], "E06")
        self.assertIsNone(d["model"])

    def test_diagnostic_types(self):
        args = ["./kern", "--json"]
        self.assertEqual(json.loads(run(*args, ok=False).stderr)["code"], "E00")
        p = run(*args, "check", "examples/raw.kn", "--raw")
        rows = list(map(json.loads, p.stderr.splitlines()))
        self.assertEqual([r["level"] for r in rows], ["warning", "info"])
        self.assertEqual(rows[0]["code"], "W01")
        p = run(*args, "build", "bench/clamp.kn", "-o", self.out)
        self.assertFalse(p.stderr or p.stdout)
        self.assertTrue(json.loads(run(*args, "audit", self.out).stderr)["crc32c"])
        a = run(*args, "smt", "examples/math.kn")
        self.assertEqual(a.stdout, run("./kern", "smt", "examples/math.kn").stdout)
        self.assertFalse(a.stderr)
        self.assertEqual(json.loads(run(*args, "check", "bench/clamp.kn",
                                        "--map", ok=False).stderr)["code"], "E00")


if __name__ == "__main__":
    unittest.main()
