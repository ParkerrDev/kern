"""Compiler scaling, archive integrity and an independent second-target replay."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from evaluation.builds import ROOT, sha, scale as s, scale_verify as verify


class Scale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(s.REPORT.read_bytes())

    def test_archive(self):
        self.assertEqual(sha(s.REPORT.read_bytes()),
                         "86be5998d8ba1a45e40760c307281c125d3e1fdd644dc35aecb3e629f4bd001a")
        result = verify.analyze(self.data)
        self.assertEqual(result["family_size"], 15)
        self.assertEqual(sum(len(r["order"]) for r in self.data["runs"] if r["block"] >= 0), 750)
        for cell in verify.pairs(self.data, verify.environment(self.data)).values():
            self.assertEqual(sum(r["first"] == "candidate" for r in cell), 15)
        self.assertEqual(self.data["capacity"], verify.CAPACITY)
        self.assertFalse(self.data["plan"]["scored"])

    def test_mutations(self):
        key = s.COUNTS[10000]
        edits = [
            lambda d: d["runs"].pop(), lambda d: d["runs"][2]["order"].reverse(),
            lambda d: d["runs"][3]["ns"].update(Kern=0),
            lambda d: d["runs"][5]["ns"].pop("Kern"),
            lambda d: d["capacity"].clear(), lambda d: d["plan"].update(scored=True),
            lambda d: d["tools"]["Kern"].update(sha256="f"*64),
            lambda d: d["jobs"][key]["Rust"].pop(), lambda d: d["sources"].clear(),
            lambda d: d["images"]["lfind/fast"]["Previous"]["image"].update(bytes=42),
            lambda d: d["images"][key]["Clang"]["full"].update(count=7),
            lambda d: d["projects"][key]["files"]["kn"].update(bytes=1),
            lambda d: d["projects"][key].update(graph="0"*64),
        ]
        for edit in edits:
            with self.subTest(line=edit.__code__.co_firstlineno):
                raw = deepcopy(self.data)
                edit(raw)
                with self.assertRaises(ValueError):
                    verify.analyze(raw)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as work:
            compiler = Path(work) / "kern-cross"
            s.build_prior(compiler, names=True, cross=True)
            for n, key in s.COUNTS.items():
                path = Path(work) / f"chain{n}.kn"
                path.write_bytes(s.sources(n)["kn"])
                for arch, prefix in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
                    out = path.with_suffix(f".{arch}")
                    p = subprocess.run([compiler, "build", path.name, "--no-solver",
                                        "--target", arch, "-o", out], cwd=work,
                                       capture_output=True, timeout=20)
                    if n == 100000:
                        cap = verify.CAPACITY[key]
                        self.assertEqual((p.returncode, p.stdout, p.stderr.decode(), out.exists()),
                                         (cap["exit"], b"", cap["stderr"], False))
                        continue
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))
                    self.assertEqual(s.oracle(n, False, [*prefix, out]), s.oracle(n, False))
                    if arch == "x86_64":
                        self.assertEqual(s.describe(out.read_bytes()), self.data["images"][key]["Kern"]["image"])


if __name__ == "__main__":
    unittest.main()
