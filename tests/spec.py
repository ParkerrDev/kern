"""Exact external specifications, including independent names and release inputs."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from session import request, session

ROOT = Path(__file__).resolve().parents[1]
EX = ROOT / "examples"
SPEC = EX / "specs"
KERN = ROOT / "kern"
TARGETS = ((KERN, "x86_64"), (ROOT / "kern-cross", "aarch64"))
IDENTITY = "spec(x)=out==x"
CAP99 = "fn main(x)=clamp(x,0,99)"
WEAK = "spec(x)=0<=out<=100 && (x!=0 || out==0)"
LOCAL = ("--order", "--no-solver")


def run(*args, status=0):
    p = subprocess.run(args, capture_output=True, timeout=15)
    if p.returncode != status:
        raise AssertionError((args, p.returncode, p.stdout[-500:], p.stderr[-500:]))
    return p


class Specification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work / "candidate.kn"
        self.src.write_text("fn main(a)=a")
        self.file = self.work / "oracle.kn"
        self.file.write_text(IDENTITY)
        self.out = self.work / "result"

    def reject(self, relation, error, *flags):
        self.file.write_text(relation)
        for tool, arch in TARGETS:
            p = run(tool, "--json", "check", self.src, "--target", arch,
                    "--spec", self.file, *flags, status=1)
            row = json.loads(p.stderr)
            self.assertEqual(row["code"], error, (relation, row))
        return row

    def test_examples_and_erasure(self):
        for tool, arch in TARGETS:
            for path, name, args, expected in (
                (EX / "clamp.kn", "clamp", [101], 100),
                (EX / "sensors.kn", "median", [9, 2, 6], 6),
                (ROOT / "bench/compact/between.kn", "between", [-1, 0, 1], 1),
                (EX / "anomaly.kn", "anomaly", [5, 7, 9, 14], 1),
                (EX / "odd.kn", "odd", [2**63-1], -1),
                (EX / f"ports/odd-{arch}.kn", "odd", [-2**63], 1),
            ):
                with self.subTest(arch=arch, name=name):
                    cmd = (tool, "build", path, "--target", arch, "-o", self.out)
                    run(*cmd)
                    image = self.out.read_bytes()
                    contract = ("--spec", SPEC / f"{name}.kn")
                    run(*cmd, *contract)
                    self.assertEqual(self.out.read_bytes(), image)
                    if name in {"clamp", "median", "between"}:
                        run(*cmd, *contract, *LOCAL)
                        self.assertEqual(self.out.read_bytes(), image)
                    if arch == "aarch64" and not shutil.which("qemu-aarch64-static"):
                        continue
                    prefix = ["qemu-aarch64-static"] if arch == "aarch64" else []
                    self.assertEqual(run(*prefix, self.out, *map(str, args)).stdout,
                                     f"{expected}\n".encode())

    def test_fold_summaries_and_argument_limits(self):
        self.file.write_text("spec()=out==5050;")
        run(KERN, "check", EX / "sum.kn", "--spec", self.file)
        self.src.write_text("fn main() ens out==10 = fold i in 10,s=0 inv s==i { s+1 }")
        self.file.write_text("spec()=out==10")
        run(KERN, "check", self.src, "--spec", self.file)
        self.reject("spec()=out==11", "E34")
        params = [f"arg{i}" for i in range(32)]
        self.src.write_text(f"fn main({','.join(params)})=int({'<='.join(params)})")
        self.file.write_text(f"spec({','.join(params)})=out==int({'>='.join(reversed(params))})")
        run(KERN, "check", self.src, "--spec", self.file)

    def test_weak_laws_and_concrete_counterexamples(self):
        self.src.write_text(CAP99)
        run(KERN, "check", self.src, "--strict", "--laws", EX / "laws.kn")
        exact = (SPEC / "clamp.kn").read_text()
        for flags in ((), ("--strict",), ("--order",)):
            row = self.reject(exact, "E34", *flags)
            self.assertEqual(row["path"], str(self.file))
            self.assertRegex(row["model"], r"v_out \(\) Int\s+99\)")
            self.assertIn("v_x", row["model"])
        self.reject(exact, "E47", *LOCAL)
        self.src.write_text("fn main(x)=clamp(x,0,100)")
        for flags in ((), ("--strict",), ("--order",)):
            row = self.reject(WEAK, "E69", *flags)
            self.assertEqual(row["path"], str(self.file))
            self.assertIn("v_out", row["model"])
        self.reject(WEAK, "E47", *LOCAL)
        self.reject("spec(x)=out==x && out!=x", "E34")
        self.reject("spec(x)=out==x || out!=x", "E69")
        self.reject("spec(x)=out==x && x!=0", "E34")

    def test_isolated_names_and_definedness(self):
        self.src.write_text("fn clamp(x,l,h)=min(max(x,l),min(99,h))\n"
                            "fn helper(x)=clamp(x,0,100)\nfn main(x)=helper(x)")
        self.reject("spec(x)=out==clamp(x,0,100)", "E34")
        for callee in ("helper", "main"):
            self.reject(f"spec(x)=out=={callee}(x)", "E17")
        self.src.write_text("fn main(x)=max(x,1)")
        self.reject("spec(x)=x/out==x/max(x,1)", "E31")
        self.reject("spec(x)=out==clamp(x,x,10)", "E32")
        self.src.write_text("fn main(x)=x+1")
        self.reject("spec(x)=out==x+1", "E30")
        self.src.write_text("fn main(x)=x\nlaw lie(x)=main(x)!=x")
        self.reject(IDENTITY, "E34")

    def test_invalid_files(self):
        for relation, error in (
            ("", "E25"), ("spec(out)=out==1", "E15"), ("spec()=out==1", "E23"),
            ("spec(x)=out+x", "E11"), ("spec(x)=x==x", "E16"), ("spec(x)=out==1", "E16"),
            ("spec(x) req x>0 = out==x", "E51"), ("law partial(x)=main(x)==x", "E51"),
            (IDENTITY + ";" + IDENTITY, "E51"), (IDENTITY + " fn more()=0", "E51"),
            *((f"spec(x:{sort})=out==x", "E51") for sort in ("u8","i32","bool","int","nat")),
        ):
            with self.subTest(relation=relation):
                self.reject(relation, error)
        self.reject(IDENTITY, "E51", "--raw")
        self.src.write_text("fn helper(x)=x")
        self.reject(IDENTITY, "E51")
        self.src.write_text("axiom truth(x)=x==x\nfn main(x)=x")
        self.reject(IDENTITY, "E99")

    def test_modes_and_publication(self):
        cmd = (KERN, "build", self.src, "-o", self.out)
        opt = ("--spec", self.file)
        for flags in ((*opt, *opt), (*opt, "--laws", self.file),
                      ("--laws", self.file, *opt), ("--spec",)):
            run(*cmd, *flags, status=1)
            self.assertFalse(self.out.exists())
        run(*cmd, "--strict", *opt)
        run(*cmd, *opt, "--strict")
        before = self.out.read_bytes()
        run(KERN, "build", self.src, *opt, "-o", self.file, status=1)
        self.assertEqual(self.file.read_text(), IDENTITY)
        for oracle in (WEAK, "spec(x)=out==x || x==0"):
            self.file.write_text(oracle)
            for flags in ((), LOCAL, ("--strict",)):
                run(*cmd, *opt, *flags, status=1)
                self.assertEqual(self.out.read_bytes(), before)
        self.assertFalse(list(self.work.glob("*.kern-tmp")))

    def test_session_and_transcript(self):
        args = ("check", self.src.name, "--spec", self.file.name)
        with session(KERN, self.work) as proc:
            for expected in ("miss", "hit"):
                self.assertEqual(request(proc, *args), expected)
            self.file.write_text("spec(x)=out==x || x==0")
            request(proc, *args, error="E69")
            self.file.write_text("spec(y)=out==y")
            for expected in ("miss", "hit"):
                self.assertEqual(request(proc, *args), expected)
        opt = (self.src, "--spec", self.file)
        text = run(KERN, "smt", *opt).stdout
        self.assertEqual(run(KERN, "smt", *opt, *LOCAL).stdout, text)
        self.assertEqual(text.count(b"(check-sat)"), 3)
        self.assertNotIn(b"Uv_main", text)
        self.assertIn(b"(=> (= v_out (Fv_main v_y)) (= v_out v_y))", text)
        self.assertIn(b"(=> (= v_out v_y) (= v_out (Fv_main v_y)))", text)
        rows = [json.loads(s) for s in run(KERN, "symbols", *opt).stdout.splitlines()]
        self.assertEqual([s["name"] for s in rows if s["path"] == str(self.file)], ["spec", "y"])


if __name__ == "__main__":
    unittest.main()
