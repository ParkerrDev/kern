"""Native list semantics, linked read-only data and independent challenges."""
import json
import random
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/prices.kn"
SPEC = ROOT / "examples/specs/prices.kn"
CPUS = ("x86_64", "aarch64")
LOW, HIGH = -(1 << 63), (1 << 63) - 1


def run(*args, error=None):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=20, check=False)
    if error is None:
        if result.returncode:
            raise AssertionError((args, result.returncode, result.stderr))
    elif result.returncode != 1 or error.encode() not in result.stderr:
        raise AssertionError((args, error, result.returncode, result.stderr))
    return result.stdout


class Lists(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.src = Path(folder.name) / "list.kn"
        self.out = self.src.with_suffix(".elf")
        self.laws = self.src.with_suffix(".laws.kn")

    def build(self, source, cpu, *args):
        self.src.write_text(source)
        run("./kern-cross", "build", self.src, "--target", cpu, "-o", self.out, *args)
        run("./kern", "audit", self.out)
        return self.out.read_bytes()

    def verify(self, cpu, arguments, expected):
        prefix = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
        self.assertEqual(run(*prefix, self.out, *map(str, arguments)), f"{expected}\n".encode())

    def test_exact_spec_and_strict_laws(self):
        self.laws.write_text("law right(i) req i>=3 = main(i)==-1")
        for cpu in CPUS:
            for args in [("--spec", SPEC), ("--strict", "--laws", self.laws)]:
                image = self.build(EXAMPLE.read_text(), cpu, *args)
                local = self.build(EXAMPLE.read_text(), cpu, *args, "--order", "--no-solver")
                self.assertEqual(local, image)
                for i, y in [(LOW, -1), (-1, -1), (0, 8), (1, 12), (2, 14), (3, -1), (HIGH, -1)]:
                    self.verify(cpu, [i], y)
                self.src.write_text(EXAMPLE.read_text().replace("14", "15"))
                run("./kern-cross", "build", self.src, "--target", cpu, "--spec", SPEC,
                    "-o", self.out, error="E34")
                self.assertEqual(self.out.read_bytes(), image)

    def test_link_and_large_distance(self):
        xs = [LOW, *range(-126, 128), HIGH]
        packed = struct.pack("<256q", *xs)
        body = " ".join(map(str, xs))
        padding = "".join(f"fn filler{k}()={k}\n" for k in range(320))
        source = (f"list a{{{body}}} list b{{42 7}}\n"
                  "fn left(i) = if 0<=i<len(a){a[i]}else{b(0)}\n" + padding +
                  "fn main(i,j) = if j==0 {left(i)} else {if 0<=i<a_count() {a(i)} "
                  "else {if 0<=j<len(b) {b[j]} else {0}}}")
        for cpu in CPUS:
            image = self.build(source, cpu)
            self.assertEqual(image.count(packed), 1)
            offset = image.index(packed)
            self.assertGreater(offset, 4096)
            for j in [0, 1]:
                for i in [0, 1, 124, 126, 254, 255]:
                    self.verify(cpu, [i, j], xs[i])
                self.verify(cpu, [256, j], 42 if j == 0 else 7)
            damaged = bytearray(image)
            damaged[offset + 7] ^= 1
            self.out.write_bytes(damaged)
            error = subprocess.run(["./kern", "audit", self.out], cwd=ROOT, capture_output=True, check=False, timeout=5)
            self.assertNotEqual(error.returncode, 0)
            self.assertIn(b"E48", error.stderr)

    def test_ghost_and_constant_reads(self):
        for cpu in CPUS:
            base = self.build("fn main()=7", cpu)
            image = self.build("list v{1 2 3} fn main()=7 law proof()=v[1]==2", cpu)
            self.assertEqual(image, base)
            self.build(f"list v{{{LOW} {HIGH}}} fn main()=v[len(v)-2]", cpu, "--no-solver")
            self.verify(cpu, [], LOW)
            self.build("list v{4} fn main()={let v=[7,8]; v[1]+v(0)+len(v)+v_count()}", cpu)
            self.verify(cpu, [], 15)

    def test_dynamic_bounds(self):
        # Both the strict subrange and the full column are read twice.
        source = (f"list v{{0 -2 3 0}} fn whole(i)=v[clamp(i,0,3)] "
                  f"fn div(i)={LOW}/v(clamp(i,1,2)) "
                  "fn main(i)=if i<0 {whole(i)+v[clamp(i,0,3)]} "
                  f"else {{if i<2 {{div(i)}} else {{{LOW}/v[clamp(i,1,2)]}}}}")
        for cpu in CPUS:
            self.build(source, cpu, "--no-solver")
            for i, answer in [(-1, 0), (0, 2**62), (1, 2**62), (2, -(2**63//3)), (HIGH, -(2**63//3))]:
                self.verify(cpu, [i], answer)
            self.build("list at{2 0 1} list v{9 8 7} fn main(i)=v[at[clamp(i,0,2)]]+1",
                       cpu, "--no-solver")
            for i, answer in enumerate([8, 10, 9]):
                self.verify(cpu, [i], answer)
        for text, code in [
            (source.replace("-2 3", "-2 -1"), "E30"),
            (source.replace("-2 3", "0 3"), "E31"),
            (source.replace("clamp(i,1,2)]", "clamp(i,2,3)]"), "E31"),
            (source.replace("clamp(i,0,3)]", "clamp(i,0,4)]"), "E20"),
            (f"list v{{{LOW} {HIGH}}} fn main(i)=v[clamp(i,0,1)]+1", "E30"),
            (f"list v{{{LOW} {HIGH}}} fn main(i)=-v[clamp(i,0,1)]", "E30"),
            ("list v{2 3} fn main(i)=100/v[i]", "E20"),
        ]:
            self.src.write_text(text)
            run("./kern", "check", self.src, "--no-solver", error="E47")
            run("./kern", "check", self.src, error=code)

    def test_overlapping_blocks(self):
        warm = ("fn a(i)=v[clamp(i,0,47)] fn b(i)=v[clamp(i,0,48)] "
                "fn c(i)=v[clamp(i,0,95)] ")
        # Warm the cache with the entire list, then vary both edges.
        for pos in (0, 1, 15, 16, 17, 31, 32, 47, 48, 62, 63, 64, 79, 80, 94, 95):
            for value, expr in [(0, "100/d"), (-1, f"{LOW}/d"), (1, f"{LOW}/(-d)"),
                                (HIGH, "d+1"), (LOW, "d-1")]:
                words = [2, -3]*48
                words[pos] = value
                header = "list v{" + " ".join(map(str, words)) + "} " + warm
                for lo, hi in ((1, 94), (16, 79), (17, 80), (31, 62), (32, 63)):
                    self.src.write_text(header + f"fn main(i)={{let d=v[clamp(i,{lo},{hi})]; {expr}}}")
                    run("./kern", "check", self.src, "--no-solver",
                        error="E47" if lo <= pos <= hi else None)

    def test_block_collisions(self):
        # With the current descriptor layout each list and count occupy
        # 2048 bytes. Lists a, c and e therefore share the same sets.
        def column(name, middle):
            values = ["2"]*206
            values[127] = middle
            return "list " + name + "{" + " ".join(values) + "} "
        text = "".join(column(name, "0" if name == "e" else "2") for name in "abcde")
        for name in "ae":
            for hi in (201, 202, 203):
                text += f"fn {name}{hi}(i)={name}[clamp(i,0,{hi})] "
        self.src.write_text(text + "fn main(i)=100/e[clamp(i,0,204)]")
        run("./kern", "check", self.src, "--no-solver", error="E47")
        run("./kern", "check", self.src, error="E31")
        for cpu in CPUS:
            self.build(text + "fn main(i)=100/a[clamp(i,0,204)]", cpu, "--no-solver")
            self.verify(cpu, [127], 50)

        # A third key evicts a. Force fresh reads from all three lists.
        text += "fn third(i)=c[clamp(i,0,200)] fn fourth(i)=c[clamp(i,0,201)] "
        text += "fn fifth(i)=c[clamp(i,0,202)] "
        for name in "ace":
            self.src.write_text(text + f"fn main(i)=100/{name}[clamp(i,0,204)]")
            run("./kern", "check", self.src, "--no-solver", error="E47" if name == "e" else None)

    def test_cached_columns(self):
        prior = ("list v{0 -2 3 -1 0} list w{7 0 5 2 6} "
                 "fn first(i)=v[clamp(i,1,2)] fn second(i)=v[clamp(i,1,3)] ")
        for expr, code in [
            ("100/v[clamp(i,1,2)]", None),
            (f"{LOW}/v[clamp(i,1,3)]", "E30"),
            ("100/v[clamp(i,0,2)]", "E31"),
            ("100/v[clamp(i,1,4)]", "E31"),
            ("100/w[clamp(i,1,2)]", "E31"),
        ]:
            self.src.write_text(prior + "fn main(i)=" + expr)
            run("./kern", "check", self.src, "--no-solver", error="E47" if code else None)
            run("./kern", "check", self.src, error=code)
        # Revisit an evicted range after scanning two other slices.
        self.src.write_text(prior + "fn third(i)=v[clamp(i,2,3)] "
                            f"fn main(i)={LOW}/v[clamp(i,1,2)]")
        run("./kern", "check", self.src, "--no-solver")

    def test_slice_exclusions(self):
        values = [0, LOW, -2, 3, 1, HIGH, -1, 7, -8]
        prefix = "list v{" + " ".join(map(str, values)) + "} fn main(i)="
        for lo in range(len(values)):
            for hi in range(lo+1, len(values)):
                part = values[lo:hi+1]
                for n in (100, LOW):
                    self.src.write_text(prefix + f"{n}/v[clamp(i,{lo},{hi})]")
                    unsafe = 0 in part or (n == LOW and -1 in part)
                    run("./kern", "check", self.src, "--no-solver", error="E47" if unsafe else None)

    def test_quoted_bytes(self):
        text = 'list s{"é #}" 0 // }\n "a\\" 34 -2}'
        values = [*"é #}".encode(), 0, 97, 92, 34, -2]
        numbers = "list s{" + " ".join(map(str, values)) + "}"
        tail = " fn main(i)=if 0<=i<len(s){s[i]}else{-1} law quote()=main(8)==34"
        for cpu in CPUS:
            expected = self.build(numbers + tail, cpu)
            self.assertEqual(self.build(text + tail, cpu), expected)
            for i, value in enumerate(values):
                self.verify(cpu, [i], value)
            self.build('list s{"'+'é'*128+'"} fn main()=s[255]', cpu)
            self.verify(cpu, [], 169)
        for body in ('""', '"a"0', '0"a"', '"a""b"'):
            self.reject("list s{"+body+"}", "E02")
        self.reject('list s{"'+'a'*255+'é"}', "E01")
        self.reject('list s{"a\nb"}', "E04")
        self.src.write_text(text + tail)
        formatted = run("build/kernfmt", self.src)
        self.assertEqual(self.build(formatted.decode(), "x86_64"), self.build(numbers + tail, "x86_64"))

    def test_errors(self):
        for body in ("", "0 -0", "02", "1,2", "1-2", "1 - 2", "true", "+1", "2*3"):
            self.reject(f"list x{{{body}}} fn main()=0", "E02")
        for value in (LOW-1, HIGH+1):
            self.reject(f"list x{{{value}}}", "E13")
        self.reject("list x{" + "0 "*257 + "}", "E01")
        self.reject("list main{1}", "E24")
        for code, text in [
            ("E15", "fn a_count()=0"), ("E15", "list a{1}"), ("E15", "fn a(i)=i"),
            ("E20", "fn main(i)=a(i)"), ("E20", "fn main()=a[-1]"),
            ("E20", "fn main()=a[a_count()]"), ("E10", "fn main()=a[true]"),
            ("E23", "fn main()=a_count(0)"), ("E23", "fn main()=a(1,2)"),
            ("E34", "law wrong()=a[0]==2"), ("E35", "never wrong()=a[0]==1"),
            ("E17", "fn main()=other[0]"), ("E17", "fn main()=len(other)"),
        ]:
            self.reject("list a{1 2} " + text, code)
        self.reject("fn a_count()=3 list a{1 2}", "E15")
        self.reject("fn main()=a[0] list a{1}", "E17")

    def reject(self, text, code):
        with self.subTest(text=text):
            self.src.write_text(text)
            run("./kern", "check", self.src, error=code)

    def test_external_namespace(self):
        self.src.write_text("list a{1} fn main()=a[0]")
        self.laws.write_text("list x{1} law ok()=main()==x(0)")
        run("./kern", "check", self.src, "--laws", self.laws, error="E25")
        self.laws.write_text("law alone()=a[0]==1")
        run("./kern", "check", self.src, "--laws", self.laws, error="E46")
        self.laws.write_text("spec()=out==a(0)")
        run("./kern", "check", self.src, "--spec", self.laws, error="E17")

    def test_integer_models(self):
        def check(text, true, diagnostic):
            self.src.write_text(text)
            args = ("./kern", "check", self.src)
            run(*args, error=None if true else diagnostic)
            run(*args, "--order", "--no-solver", error=None if true else "E47")
            if not true:
                run(*args, "--order", error=diagnostic)

        for base in (LOW, -5000, -4, -1, 0, 1, 888, HIGH-4):
            for width in range(1, 5):
                for left in ("<", "<="):
                    for right in ("<", "<="):
                        text = f"never between(x:int)={base}{left}x{right}{base+width}"
                        with self.subTest(source=text):
                            check(text, width == 1 and left == right == "<", "E35")
        rng = random.Random(23468)
        for _ in range(110):
            values = [rng.randrange(-5, 6) for _ in range(rng.randrange(1, 10))]
            index = rng.randrange(len(values))
            proposed = values[index] + rng.randrange(2)
            text = (f"list x{{{' '.join(map(str, values))}}} "
                    "fn main(i)=if 0<=i<len(x){x[i]}else{99} "
                    f"law target(i) req i=={index}=main(i)=={proposed}")
            with self.subTest(source=text):
                check(text, proposed == values[index], "E34")

    def test_formatter_and_symbols(self):
        source = "list t{" + "7 -2 " * 40 + "} list x{5} fn list(i) req i>0 =i-1 fn main()=list(t[0])"
        self.src.write_text(source)
        formatted = run("build/kernfmt", self.src)
        self.src.write_bytes(formatted)
        run("build/kernfmt", "--check", self.src)
        entries = [json.loads(row) for row in run("./kern", "symbols", self.src).splitlines()]
        lists = [(row["name"], row["count"]) for row in entries if row["kind"] == "list"]
        self.assertEqual(lists, [("t", 80), ("x", 1)])
        for row in entries:
            self.assertTrue(formatted[row["byte"]:].startswith(row["name"].encode()))
        self.build(formatted.decode(), "x86_64")
        self.verify("x86_64", [], 6)


if __name__ == "__main__":
    unittest.main()
