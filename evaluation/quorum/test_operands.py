"""Exercise pure selections through both native task backends."""
import itertools
from pathlib import Path
import subprocess
import tempfile
import unittest

LOW, HIGH = -(1 << 63), (1 << 63) - 1


class Operands(unittest.TestCase):
    def compare(self, helpers, body, expected):
        with tempfile.TemporaryDirectory(dir="build") as folder:
            path = Path(folder) / "operands.metl"
            path.write_text(helpers + "\ntask { proc main() {\n" + body + "\nreturn 0; } }")
            images = {}
            for arch in ("x86_64", "aarch64"):
                runner = [] if arch == "x86_64" else ["qemu-aarch64-static"]
                for opt in (False, True):
                    exe = path.with_suffix("")
                    cmd = ["./kern-cross", "build", path, "--io", "--target", arch, "-o", exe]
                    if opt:
                        cmd.append("--opt")
                    subprocess.run([*cmd, "--map"], check=True, timeout=20)
                    images[arch, opt] = exe.read_bytes()
                    subprocess.run(cmd, check=True, timeout=20)
                    self.assertEqual(exe.read_bytes(), images[arch, opt])
                    self.assertEqual(subprocess.check_output([*runner, exe], timeout=10), expected)
            return images

    def test_signed(self):
        helpers = """fn lo(a,b)=min(a,b)
fn hi(a,b)=max(a,b)
fn mid(a,b,c)=median(a,b,c)
fn nested(a,b,c)=min(max(a,b),max(c,lo(a,b)))
fn bound(a,b,c)=clamp(c,min(a,b),max(a,b))
fn branch(a,b,c)=max(a,if a<b {b} else {c})
fn same(a,b)=median(a,b,a)"""
        calls, answers = [], []
        for a, b, c in itertools.product((LOW, -1, 0, 1, HIGH), repeat=3):
            mid = sorted((a, b, c))[1]
            for name, args, value in (
                ("lo", (a, b), min(a, b)), ("hi", (a, b), max(a, b)),
                ("mid", (a, b, c), mid), ("nested", (a, b, c), mid),
                ("bound", (a, b, c), mid), ("branch", (a, b, c), max(a, b if a < b else c)),
                ("same", (a, b), a)
            ):
                calls.append(f"number(1,{name}({','.join(map(str, args))})); byte(1,10);")
                answers.append(f"{value}\n")
        images = self.compare(helpers, "\n".join(calls), "".join(answers).encode())
        direct, optimized = images["x86_64", False], images["x86_64", True]
        self.assertLess(len(optimized), len(direct))
        self.assertIn(bytes.fromhex("48 8b 4d 18 48 8b 55 10"), optimized)
        self.assertIn(bytes.fromhex("59 48 39 c8 48 0f 4c c1"), optimized)

    def test_local_displacements(self):
        # Exercise both sides of the signed one-byte displacement limit.
        defs = [f"let v{i}=min(x,{i});" for i in range(18)]
        chain = "v0"
        for i in range(1, 15):
            chain = f"max({chain},v{i})"
        helpers = "fn deep(x)={" + "".join(defs) + f"median({chain},v15,max(v16,v17))" + "}"
        images = self.compare(helpers,
                              "number(1,deep(-91)); number(1,deep(99));", b"-9115")
        self.assertIn(bytes.fromhex("48 8b 85 78 ff ff ff"), images["x86_64", True])

    def test_reject_unordered(self):
        with tempfile.TemporaryDirectory(dir="build") as folder:
            path = Path(folder) / "bad.metl"
            path.write_text("fn bad(a)=clamp(a,2,1) task {proc main(){return bad(3);}}")
            exe = path.with_suffix("")
            p = subprocess.run(["./kern", "build", path, "--io", "--opt", "-o", exe],
                               capture_output=True, timeout=20)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(b"E32", p.stderr)
            self.assertFalse(exe.exists())
