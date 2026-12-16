"""Fault injection against the executable format and runtime primitives."""
from pathlib import Path
from random import Random
import tempfile
import unittest

from compiler import run, MIN, MAX


def crc32c(data):
    crc = 0xffffffff
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0x82f63b78 if crc & 1 else 0)
    return crc ^ 0xffffffff


class Resilience(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="build")
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "input.kn"
        self.bin = self.src.with_suffix(".bin")

    def compile(self, source):
        self.src.write_text(source)
        run("./kern", "build", self.src, "-o", self.bin)

    def test_file_rot(self):
        self.compile("fn main() = 42")
        original = self.bin.read_bytes()
        self.assertEqual(crc32c(b"123456789"), 0xe3069283)
        self.assertEqual(crc32c(original[:-4]), int.from_bytes(original[-4:], "little"))
        run("./kern", "audit", self.bin)
        changed = bytearray(original)
        for pos in range(len(changed) * 8):
            changed[pos//8] ^= 1 << (pos%8)
            self.bin.write_bytes(changed)
            run("./kern", "audit", self.bin, expected=1)
            changed[pos//8] ^= 1 << (pos%8)
        print(f"Rejected all {len(changed)*8} single-bit file mutations")
        for damaged in [original[:-1], original+b"0", b"", original[:64]]:
            self.bin.write_bytes(damaged)
            run("./kern", "audit", self.bin, expected=1)
        # Only execute changes confined to the return constant or checksum.
        for pos in [original.index(b"\x2a\x00\x00\x00", 176), len(original)-1]:
            changed = bytearray(original)
            changed[pos] ^= 1
            self.bin.write_bytes(changed)
            self.assertEqual(run(self.bin, expected=65).stdout, b"")

    def test_runtime_primitives(self):
        obj = self.src.with_suffix(".o")
        run("as", "--64", "tests/faults.s", "-o", obj)
        run("ld", obj, "-o", self.bin)
        run(self.bin)
        run(self.bin, "different", expected=66)
        run(self.bin, "bad", "watch", expected=67)

    def test_sensors(self):
        run("./kern", "build", "examples/sensors.kn", "--laws",
            "examples/sensors.laws.kn", "--strict", "-o", self.bin)
        rng = Random(37)
        triples = [(MIN, MAX, 1), (MAX, 42, 42), (MIN, MIN, MAX), (MAX, MAX, MIN)]
        triples.extend(tuple(rng.randint(MIN, MAX) for _ in range(3)) for _ in range(128))
        for readings in triples:
            got = run(self.bin, *map(str, readings)).stdout
            self.assertEqual(int(got), sorted(readings)[1])
        for args in [[], ["1"], ["1","2","3","4"], ["1","2",str(MAX+1)], ["1","-","2"]]:
            run(self.bin, *args, expected=64)

    def test_keep_and_watch(self):
        self.compile("fn main(x) = { keep v=x; keep ok=v>=0; watch ok==(x>=0); v }")
        self.assertEqual(run(self.bin, str(MIN)).stdout, f"{MIN}\n".encode())
        self.assertEqual(run(self.bin, str(MAX)).stdout, f"{MAX}\n".encode())
        for src, code in [
            ("fn main(x)={watch x!=0; x}", b"E49"),
            ("fn main(x)={watch x; x}", b"E11"),
            ("fn main()={keep x=[1]; x[0]}", b"E50"),
            ("law f()={keep x=1; x==1}", b"E50"),
            ("raw fn main()={watch true; 1}", b"E50"),
            ("fn main(a,b:bool)=if b { a } else { 0 }", b"E24"),
            ("fn main(a,b:u8)=if b==0 { a } else { b }", b"E24"),
        ]:
            self.src.write_text(src)
            error = run("./kern", "check", self.src, "--raw", expected=1)
            self.assertIn(code, error.stderr)

    def test_anomaly_policy(self):
        run("./kern", "build", "examples/anomaly.kn", "--laws",
            "examples/outlier.laws.kn", "--strict", "-o", self.bin)
        rng = Random(24)
        cases = [(99, 100, 101, x) for x in (96, 97, 100, 103, 104)]
        cases += [(5, 5, 5, 6), (5, 5, 5, 5), (MIN, 1, 1, 1), (1, 1, 1, MAX),
                  (-2**31, 0, 2**31-1, 2**31-1)]
        cases += [tuple(rng.randint(-100, 100) for _ in range(4)) for _ in range(64)]
        for case in cases:
            *base, x = case
            center = sorted(base)[1]
            mad = sorted(abs(n-center) for n in base)[1]
            valid = all(-2**31 <= n < 2**31 for n in case)
            expected = int(abs(x-center) > 3*mad) if valid else -1
            self.assertEqual(int(run(self.bin, *map(str, case)).stdout), expected)

    def test_threshold_change(self):
        source = Path("examples/anomaly.kn").read_text()
        self.assertEqual(source.count("3*mad"), 1)
        self.src.write_text(source.replace("3*mad", "2*mad"))
        # The status range and special cases alone do not determine the threshold.
        run("./kern", "build", self.src, "--strict", "--laws",
            "examples/anomaly.laws.kn", "-o", self.bin)
        self.assertEqual(run(self.bin, "99", "100", "101", "103").stdout, b"1\n")
        p = run("./kern", "check", self.src, "--strict", "--laws",
                "examples/outlier.laws.kn", expected=1)
        self.assertIn(b"E34", p.stderr)

    def test_fold_summary_keeps_branch_guard(self):
        # The contract of count cannot be asserted for an invalid argument
        # on an untaken path. Doing so could prove a false statement.
        self.src.write_text("""fn count(n:u8) ens out==n && out>=0 =
          fold i in n,s=0 inv s==i { s+1 }
        fn wrap(x) = if x>=0 && x<=255 {count(x)} else {0}
        fn main(x)=wrap(x)""")
        self.bin.write_text("law bad(x) req x<0 = main(x)==1")
        p = run("./kern", "check", self.src, "--laws", self.bin, expected=1)
        self.assertIn(b"E34", p.stderr)
        self.bin.write_text("law valid(x:u8) = main(x)==x")
        run("./kern", "check", self.src, "--laws", self.bin, "--strict")

    def test_max_parameters(self):
        names = ",".join(f"x{i}" for i in range(32))
        checks = " && ".join(f"x{i}=={i}" for i in range(32))
        self.compile(f"fn main({names})=if {checks} {{ 1 }} else {{ 0 }}")
        self.assertEqual(run(self.bin, *map(str, range(32))).stdout, b"1\n")

    def test_extrema(self):
        self.compile("fn main(x,y)=min(x,y)")
        self.assertEqual(run(self.bin, str(MAX), str(MIN)).stdout, f"{MIN}\n".encode())
        self.src.write_text("fn main(x)=min(100,max(x,0))+1")
        run("./kern", "build", self.src, "--no-solver", "-o", self.bin)
        self.assertEqual(run(self.bin, str(MAX)).stdout, b"101\n")
        self.src.write_text("fn main(x)=max(x,0)+1")
        self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_strict_laws(self):
        flags = ["--strict", "--laws", self.src]
        for claim in ["law empty(x)=main(x)==main(x)",
                      "never empty(x)=main(x)!=main(x)",
                      "law empty(x)=true || main(x)>0",
                      "law empty(x)=main(x)<=9223372036854775807",
                      "law empty(x) req main(x)>0 = true"]:
            self.src.write_text(claim)
            p = run("./kern", "check", "examples/clamp.kn", *flags, expected=1)
            self.assertIn(b"E52", p.stderr)
        run("./kern", "check", "examples/clamp.kn", "--strict", expected=1)
        run("./kern", "check", "examples/clamp.kn", *flags, "--raw", expected=1)
        self.src.write_text("law exact()=main()==5050")
        run("./kern", "check", "examples/sum.kn", *flags)
        self.src.write_text("law wrong()=main()==0")
        p = run("./kern", "check", "examples/sum.kn", *flags, expected=1)
        self.assertIn(b"E34", p.stderr)

    def test_strict_reference_independence(self):
        flags = ("--strict", "--laws", self.bin)
        self.bin.write_text("law expected(x)=main(x)==reference(x)")
        for body in ("x", "max(x,0)", "min(x,99)"):
            self.src.write_text(f"fn main(x)={body} fn alias(x)=main(x) def reference(x)=alias(x)")
            run("./kern", "check", self.src, "--laws", self.bin)
            for action in ("check", "smt"):
                p = run("./kern", action, self.src, *flags, expected=1)
                self.assertIn(b"E52 strict law helper depends on main", p.stderr)
        for helper, claim in [
            ("fn alias(x)=main(x)", "never diff(x)=main(x)!=alias(x)"),
            ("def alias(x)=main(x)", "law guard(x) req alias(x)>0 = main(x)>0"),
            ("fn alias(x)=if false {main(x)} else {x}", "law same(x)=main(x)==alias(x)"),
            ("fn alias(x) req main(x)==x=x", "law same(x)=main(x)==alias(x)"),
            ("fn alias(x) ens out==main(x)=x", "law same(x)=main(x)==alias(x)"),
        ]:
            self.src.write_text("fn main(x)=x " + helper)
            self.bin.write_text(claim)
            run("./kern", "check", self.src, "--laws", self.bin)
            p = run("./kern", "check", self.src, *flags, "--order", "--no-solver", expected=1)
            self.assertIn(b"E52 strict law helper depends on main", p.stderr)
        self.src.write_text("fn main()=7 def alias()=main()")
        self.bin.write_text("law same()=main()==alias()")
        self.assertIn(b"E52", run("./kern", "check", self.src, *flags, expected=1).stderr)

    def test_strict_helper_graph(self):
        # Every function returns its argument. Walk from each external
        # reference back to main independently of the compiler's flags.
        rng = Random(314159)
        graph = {"base": (), "main": ("base",)}
        source = ["fn base(x)=x", "fn main(x)=base(x)"]
        for n in range(32):
            name = f"node{n}"
            pool = list(graph) if n % 3 else ["base", *(f"node{k}" for k in range(0, n, 3))]
            left, right = rng.choices(pool, k=2)
            graph[name] = (left, right)
            source.append(f"fn {name}(x)=if x<0 {{{left}(x)}} else {{{right}(x)}}")
        self.src.write_text("\n".join(source))
        rejected = 0
        for name in graph:
            if name == "main":
                continue
            seen, todo = set(), [name]
            while todo:
                item = todo.pop()
                if item not in seen:
                    seen.add(item)
                    todo.extend(graph[item])
            self.bin.write_text(f"law same(x)=main(x)=={name}(x)")
            dependent = "main" in seen
            result = run("./kern", "check", self.src, "--strict", "--laws", self.bin,
                         expected=int(dependent))
            if dependent:
                self.assertIn(b"E52 strict law helper depends on main", result.stderr)
                rejected += 1
        self.assertGreater(rejected, 8)
        self.assertLess(rejected, len(graph)-8)

    def test_strict_independent_helpers(self):
        self.src.write_text("fn main_alt(x)=x fn main(x)=main_alt(x) fn copy(x)=main(x) "
                            "def reference(x)=main_alt(x) law local(x)=copy(x)==x")
        self.bin.write_text("law independent(x)=main(x)==reference(x) "
                            "never decreasing(x,y) req x<y = main(x)>main(y)")
        flags = ("--strict", "--laws", self.bin)
        run("./kern", "check", self.src, *flags)
        self.bin.write_text("law wrong(x)=main(x)>reference(x)")
        self.assertIn(b"E34", run("./kern", "check", self.src, *flags, expected=1).stderr)
        self.bin.write_text("spec(x)=out==x")
        run("./kern", "check", self.src, "--spec", self.bin)

    def test_functional_mutations(self):
        # All these wrong implementations are safe and use every parameter.
        variants = [
            "max(max(a,b),c)", "min(min(a,b),c)",
            "min(max(a,b),c)", "max(min(a,b),c)",
            "if a<b {b} else {c}", "if b<c {a} else {b}",
            "if a==b {a} else {c}", "if a==c {a} else {b}",
            "max(min(a,c),min(max(a,b),c))",
            "min(max(a,c),max(min(a,b),c))",
        ]
        for expr in variants:
            self.src.write_text(f"fn main(a,b,c)={expr}")
            run("./kern", "check", self.src)
            result = run("./kern", "check", self.src, "--strict", "--laws",
                         "examples/sensors.laws.kn", expected=1)
            self.assertRegex(result.stderr, b"E3[45]")
        print(f"Rejected all {len(variants)} type-correct median mutations")


if __name__ == "__main__":
    unittest.main(verbosity=2)
