"""Exercise the release recipes with disposable keys and private output paths."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"x86_64": 62, "aarch64": 183}
OTHER = {"x86_64": "aarch64", "aarch64": "x86_64"}


class Release(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.file = self.work / "program"
        self.sig = self.work / "program.sig"
        self.env = os.environ.copy()
        # Sub-makes must never inherit a user's release keys or destination.
        for name in ("MAKEFLAGS", "MAKEOVERRIDES", "MFLAGS", "GNUMAKEFLAGS", "MAKEFILES",
                     "ARTIFACT", "SEAL_TARGET", "SIGN_KEY", "VERIFY_KEY", "SOURCE", "LAWS", "SPEC"):
            self.env.pop(name, None)
        self.keys("test")

    def keys(self, name):
        secret = self.work / name
        public = self.work / (name + ".pub")
        for args in (("genpkey", "-algorithm", "ML-DSA-65", "-out", secret),
                     ("pkey", "-in", secret, "-pubout", "-out", public)):
            subprocess.run(["openssl", *args], check=True, env=self.env, timeout=20)

    def recipe(self, action, target=None, *, reject=False, **options):
        params = dict(ARTIFACT=self.file, VERIFY_KEY=self.work / "test.pub")
        if action == "seal":
            params["SIGN_KEY"] = self.work / "test"
        if target is not None:
            params["SEAL_TARGET"] = target
        cmd = ["make", "-s", "-j1", action, *(f"{k}={v}" for k, v in (params | options).items())]
        out = subprocess.run(cmd, cwd=ROOT, capture_output=True, env=self.env, timeout=30)
        self.assertEqual(out.returncode != 0, reject, (cmd, out.stdout, out.stderr))
        return out.stderr

    def test_default_and_damage(self):
        self.recipe("seal")
        self.recipe("authenticate")
        self.assertEqual(int.from_bytes(self.file.read_bytes()[18:20], "little"), 62)
        with self.file.open("ab") as out:
            out.write(b"x")
        self.recipe("authenticate", reject=True)

    def test_exact_specification_before_signing(self):
        for arch in TARGETS:
            self.recipe("seal", arch, SOURCE=f"examples/ports/odd-{arch}.kn",
                        SPEC="examples/specs/odd.kn")
            self.recipe("authenticate", arch)
        before = self.file.read_bytes(), self.sig.read_bytes()
        weak = self.work / "weak relation.kn"
        weak.write_text("spec(x)=out==x || 0<=out<=100\n")
        for options in (dict(SPEC=weak), dict(SPEC=""), dict(SPEC=self.work / "absent"),
                        dict(SPEC="examples/specs/odd.kn"),
                        dict(SPEC="examples/specs/clamp.kn", LAWS="examples/laws.kn")):
            with self.subTest(options=options):
                self.recipe("seal", reject=True, **options)
                self.assertEqual((self.file.read_bytes(), self.sig.read_bytes()), before)
        self.recipe("authenticate", "aarch64")

    def test_portable_law_and_machine_identity(self):
        self.keys("other")
        signed = {}
        for arch, machine in TARGETS.items():
            with self.subTest(arch=arch):
                source = f"examples/ports/odd-{arch}.kn"
                self.recipe("seal", arch, SOURCE=source, LAWS="examples/odd.laws.kn")
                self.recipe("authenticate", arch)
                data, sig = self.file.read_bytes(), self.sig.read_bytes()
                self.assertEqual(int.from_bytes(data[18:20], "little"), machine)
                self.assertIn(b"unexpected Kern ELF target", self.recipe("authenticate", OTHER[arch], reject=True))
                self.recipe("authenticate", arch, reject=True, VERIFY_KEY=self.work / "other.pub")
                self.sig.write_bytes(sig[:-1])
                self.recipe("authenticate", arch, reject=True)
                self.sig.write_bytes(sig)
                self.file.write_bytes(data[:18] + TARGETS[OTHER[arch]].to_bytes(2, "little") + data[20:])
                self.recipe("authenticate", OTHER[arch], reject=True)
                self.file.write_bytes(data)
                self.recipe("authenticate", arch)
                signed[arch] = data, sig
        self.sig.write_bytes(signed["x86_64"][1])
        self.recipe("authenticate", "aarch64", reject=True)

    def test_failed_build_preserves_publication(self):
        self.recipe("seal")
        self.keys("other")
        before = self.file.read_bytes(), self.sig.read_bytes()
        for arch, options in [
            ("x86_64", {"SOURCE": "examples/raw.kn"}),
            ("aarch64", {"SOURCE": "examples/raw-arm.kn"}),
            ("aarch64", {"SOURCE": "examples/ports/odd-x86_64.kn", "LAWS": "examples/odd.laws.kn"}),
            ("x86_64", {"SOURCE": "examples/ports/odd-x86_64.kn", "LAWS": "examples/laws.kn"}),
            ("aarch64", {"VERIFY_KEY": self.work / "other.pub"}),
            ("unknown", {}),
        ]:
            with self.subTest(arch=arch, options=options):
                self.recipe("seal", arch, reject=True, **options)
                self.assertEqual((self.file.read_bytes(), self.sig.read_bytes()), before)
        self.recipe("authenticate")


if __name__ == "__main__":
    unittest.main()
