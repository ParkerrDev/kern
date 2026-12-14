"""Link register chains, then exercise every entry, map and boundary."""
from pathlib import Path
import json
import operator
import random
import struct
import subprocess
import tempfile
import unittest

MIN, MAX = -(1 << 63), (1 << 63)-1
OPS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt,
       ">": operator.gt, "<=": operator.le, ">=": operator.ge}


def run(*args):
    return subprocess.run(args, capture_output=True, timeout=15, check=True).stdout


def source(n, end=True):
    rows = []
    for i in range(n):
        name = "main" if end and i == n-1 else f"f{i}"
        expr = f"if x=={i} {{{i-1}}} else {{x}}"
        if i:
            expr = f"f{i-1}({expr})"
        rows.append(f"fn {name}(x)={expr}")
    return "\n".join(rows) + "\n"


class Chain(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.src, self.exe = self.folder/"program.kn", self.folder/"program"

    def build(self, text, *flags):
        self.src.write_text(text)
        options = [self.src, "--no-solver", *flags]
        run("./kern", "build", *options, "-o", self.exe)
        run("./kern", "audit", self.exe)
        options = [o for o in options if o != "--map"]
        return [json.loads(r) for r in run("./kern", "symbols", *options).splitlines()]

    def check(self, x, expected):
        self.assertEqual(run(self.exe, str(x)), f"{expected}\n".encode())

    def test_map_and_abi(self):
        for n in (1, 2, 3, 31, 32, 33, 34, 63, 64, 65, 97):
            text = source(n)
            with self.subTest(n=n):
                rows = self.build(text, "--map")
                mapped = self.exe.read_bytes()
                offsets = {r["offset"]: r["line"] for r in rows if r["kind"] == "fn"}
                self.assertEqual(len(offsets), n)
                params = [r for r in rows if r["kind"] == "parameter"]
                self.assertEqual([(r["register"], r["frame"]) for r in params], [("rax", None)]*n)
                data = self.exe.with_suffix(".kmap").read_bytes()
                lines = list(struct.iter_unpack("<QQ", data[48:-8]))
                self.assertEqual(lines[:-1], sorted(offsets.items()))
                self.assertEqual(lines[-1], (int.from_bytes(mapped[24:32], "little"), 0))
                for pos, line in (lines[0], lines[n//2], lines[n-1]):
                    actual = run("build/kern-locate", self.src, self.exe.with_suffix(".kmap"),
                                 self.exe, str(pos))
                    self.assertTrue(actual.startswith(f"{self.src}:{line}\n".encode()))
                self.build(text)
                self.assertEqual(mapped, self.exe.read_bytes())
                for x in [MIN, -1, 0, n//2, n-1, n, MAX]:
                    self.check(x, -1 if x in range(n) else x)

    def test_reenter_every_slot(self):
        for n in range(32):
            # A later definition calls an interior function. The target skips
            # all newer steps and must still run through the final return.
            rows = self.build(source(32, False) + f"fn main(x)=f{n}(x)")
            pos = next(r["offset"] for r in rows if r["name"] == f"f{n}")
            self.assertEqual(pos, 176 + 17*(31-n))
            self.check(n, -1)
            self.check(n+1, n+1)
            self.check(MAX, MAX)
            self.check(MIN, MIN)

    def test_non_tail_and_external_entries(self):
        body = source(32, False)
        self.build(body + "fn main(x)=if x<8 {f3(x)} else {f20(x)}")
        for x in [MIN, 0, 3, 4, 8, 19, 20, 21, MAX]:
            self.check(x, -1 if 0 <= x <= (3 if x < 8 else 20) else x)
        self.build(body + "fn main(x)=f5(f17(x))")
        self.check(17, -1)
        self.check(18, 18)
        text = source(1) + "fn later(y)=main(if y==8 {0} else {y})"
        rows = self.build(text, "--map")
        self.assertEqual(next(r["offset"] for r in rows if r["name"] == "main"), 176)
        self.check(8, 8)
        self.check(0, -1)

    def test_unrelated_declarations_and_task_import(self):
        rows = self.build(source(15, False) + "fn keepx(v)=v\nfn main(x)=f14(if x==27 {7} else {x})")
        self.check(27, -1)
        self.check(17, 17)
        self.assertEqual(next(r["offset"] for r in rows if r["name"] == "f0"), 176)
        text = "fn choose(x)=if x==7 {42} else {x}\ntask {proc main(){return choose(7);}}"
        for flags in ([], ["--opt"]):
            rows = self.build(text, "--io", *flags)
            arg = next(r for r in rows if r["owner"] == "choose")
            self.assertEqual((arg["register"], arg["frame"]), (None, 16))
            proc = subprocess.run([self.exe], capture_output=True, timeout=10)
            self.assertEqual((proc.returncode, proc.stdout, proc.stderr), (42, b"", b""))

    def test_signed_composition(self):
        rng = random.Random(84117)
        keys = [-(1 << 31), -1, 0, 1, (1 << 31)-1]
        for n in (2, 7, 31, 32, 34, 96):
            rows, rules = [], []
            for i in range(n):
                op, k, y, swap = rng.choice(list(OPS)), rng.choice(keys), rng.choice(keys), rng.randrange(2)
                yes, no = ("x", y) if swap else (y, "x")
                expr = f"if x{op}{k} {{{yes}}} else {{{no}}}"
                if i:
                    expr = f"f{i-1}({expr})"
                rows.append(f"fn {'main' if i == n-1 else f'f{i}'}(x)={expr}")
                rules.append((OPS[op], k, y, swap))
            self.build("\n".join(rows), "--map")
            for x in [MIN, *keys, MAX, *rng.choices(range(-1024, 1024), k=8)]:
                want = x
                for test, k, value, swap in reversed(rules):
                    if test(want, k) != swap:
                        want = value
                self.check(x, want)


if __name__ == "__main__":
    unittest.main()
