"""Black-box checks of the assembler-built compiler and generated programs."""
import os
from pathlib import Path
import random
import struct
import subprocess
import tempfile
import unittest

MIN = -(2**63)
MAX = 2**63 - 1


def run(*args, expected=0):
    got = subprocess.run(args, capture_output=True, timeout=10)
    if got.returncode != expected:
        raise AssertionError((args, got.returncode, got.stdout, got.stderr))
    return got


def product_cases():
    # Exclude any subset of {-1,0,1} independently from each factor.
    # Enumerate the actual products without consulting compiler bounds.
    factors = []
    for lo in range(-2, 3):
        for hi in range(lo, 3):
            for excluded in ((), (0,), (-1,), (0, -1), (1,), (0, 1), (-1, 1), (-1, 0, 1)):
                values = set(range(lo, hi+1)).difference(excluded)
                if values:
                    factors.append((lo, hi, excluded, values))
    for a, b, left, xs in factors:
        for c, d, right, ys in factors:
            products = {x*y for x in xs for y in ys}
            guard = " && ".join(f"{name}!={v}" for name, excluded in
                                (("p", left), ("q", right)) for v in excluded)
            # On the full span also exercise each pair of unit masks
            # through negation, where a product of +1 is the trap.
            signs = (1, -1) if (a, b, c, d) == (-2, 2, -2, 2) else (1,)
            for sign in signs:
                divisor = "(p*q)" if sign == 1 else "(-(p*q))"
                body = f"{MIN}/{divisor}"
                if guard:
                    body = f"if {guard} {{{body}}} else {{0}}"
                text = (f"fn main(x,y)={{let p=clamp(x,{a},{b}); "
                        f"let q=clamp(y,{c},{d}); {body}}}")
                yield text, sign, not products.isdisjoint({0, -sign})


class Kern(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="build")
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "case.kn"
        self.bin = self.src.with_suffix(".bin")

    def compile(self, text, *flags):
        self.src.write_text(text)
        return run("./kern", "build", self.src, *flags, "-o", self.bin)

    def example(self, name, *flags):
        return self.compile(Path(f"examples/{name}.kn").read_text(), *flags)

    def result(self, expected, *xs):
        self.assertEqual(run(self.bin, *map(str, xs)).stdout, f"{expected}\n".encode())

    def test_lexeme_boundaries(self):
        for length in (*range(1, 11), 1023, 1024):
            name = ("Z_a0B9cD7" * 114)[:length]
            number = "0123456789"[:min(length, 10)]
            self.compile(f"fn main({name})=if {name}=={number} {{1}} else {{0}}")
            self.result(1, int(number))
            self.result(0, int(number) + 1)
        self.src.write_text("fn main(" + "z"*1025 + ")=0")
        self.assertIn(b"E01", run("./kern", "check", self.src, expected=1).stderr)
        self.compile("fn main(x)=if x<=3&&x!=2||x>=7 {1} else {0}//end")
        for x in range(9):
            self.result(int((x <= 3 and x != 2) or x >= 7), x)
        for op in ("!", "&", "|", "===", "!==", "<==", ">==", "&&&", "|||"):
            self.src.write_text(f"fn main(x)=if x{op}0 {{1}} else {{0}}")
            run("./kern", "check", self.src, expected=1)

    def test_rejections(self):
        cases = [
            ("fn main(x) = x+1", "E30"),
            ("fn main(x) = -x", "E30"),
            ("fn main(x) = x*x", "E30"),
            ("fn main(x) = 1/x", "E31"),
            ("fn main() = -9223372036854775808 / -1", "E30"),
            ("fn main() = -9223372036854775808 % -1", "E30"),
            ("fn main() = 9223372036854775808", "E13"),
            ("fn main() = true + 1", "E12"),
            ("fn main() = if 1 {1} else {2}", "E11"),
            ("fn main() = if true {true} else {0}", "E12"),
            ("fn main() = main()", "E17"),
            ("fn main() = { let a=10; 0 }", "E16"),
            ("fn main(x) = { let x=x; x }", "E15"),
            ("fn main(x) = { let a=[1,2]; a[x] }", "E20"),
            ("fn main() = { let a=[0]; let b=a; b[0]+a[0] }", "E18"),
            ("fn main() = { let a=[0]; let b=a; len(a)+len(b) }", "E18"),
            ("fn main() = { let a=[0]; if true {let b=a; b[0]} else {0} }", "E19"),
            ("fn main() = [1,2]", "E12"),
            ("fn main(x) req x>0 = x", "E24"),
            ("fn f(x) req x>0 && x<0 = x", "E37"),
            ("fn f(x) req x>0 = x fn main() = f(0)", "E32"),
            ("fn f(x:u8) = x fn main() = f(256)", "E32"),
            ("fn f(x) = x fn main() = f()", "E23"),
            ("fn f(x) ens out>x = x", "E33"),
            ("law wrong(x:int) = x>x", "E34"),
            ("never wrong(x:int) = x==0", "E35"),
            ("fn main() = { prove 2+2==5; 0 }", "E36"),
            ("def f(x:int) = x fn main() = f(1)", "E22"),
            ("fn main(x:int) = x", "E22"),
            ("fn f(n) ens out==n = fold i in n,s=0 inv s==i {s+1}", "E41"),
            ("fn f(n:u8) ens out==n = fold i in n,s=1 inv s==i {s+1}", "E42"),
            ("fn f(n:u8) ens out==n = fold i in n,s=0 inv s==i {s+2}", "E43"),
            ('fn main() = bytes(0) "90"', "E62"),
            ('raw fn main() = asm(1) "inc rax"', "E62"),
            ("fn main() = " + "(" * 300 + "0" + ")" * 300, "E01"),
        ]
        self.bin.write_bytes(b"previous output")
        for src, code in cases:
            with self.subTest(src=src):
                self.src.write_text(src)
                p = run("./kern", "build", self.src, "-o", self.bin, expected=1)
                self.assertIn(code.encode(), p.stderr)
                self.assertEqual(self.bin.read_bytes(), b"previous output")

    def test_counterexample(self):
        self.src.write_text("fn main(x) = x+1")
        p = run("./kern", "check", self.src, expected=1)
        self.assertIn(str(MAX).encode(), p.stderr)
        self.assertIn(b":1: E30", p.stderr)

    def test_contract_and_law(self):
        self.example("clamp", "--laws", "examples/laws.kn")
        for x in [MIN, -200, -1, 0, 55, 100, 101, MAX]:
            self.result(min(max(0, x), 100), x)
        self.src.write_text("fn main(x) = x")
        p = run("./kern", "check", self.src, "--laws", "examples/laws.kn", expected=1)
        self.assertIn(b"examples/laws.kn:2: E35", p.stderr)
        run("./kern", "check", self.src, "--laws", "examples/raw.kn", "--raw", expected=1)

    def test_signed_io(self):
        self.compile("fn main(x)=x")
        for x in [MIN, MIN+1, -100, 0, 1, MAX]:
            self.result(x, x)
        for args in [[], [""], ["-"], ["1", "2"], [" "], ["1a"], [str(MAX+1)], [str(MIN-1)]]:
            run(self.bin, *args, expected=64)

    def test_signed_product_ranges(self):
        # Four signs, a zero factor, and a product feeding another operation.
        for text in ("fn f(x:i32,y:i32)=x*y", "fn f(x:i32,y:u8)=x*(y-300)",
                     "fn f(x:u8,y:u8)=(x-300)*(y-400)",
                     "fn f(x:i32,y:i32)=x*y+4611686018427387903",
                     "fn f(x:i32,y:i32)=x*y-4611686020574871552"):
            self.src.write_text(text)
            run("./kern", "check", self.src, "--no-solver")
            self.assertNotIn(b"(check-sat)", run("./kern", "smt", self.src).stdout)
        self.compile("fn main(x)=x*0+1", "--no-solver")
        for x in (MIN, 0, MAX):
            self.result(1, x)

        # Only one corner exceeds i64. Rotate it through all four positions.
        for a in ("x-3037000500", "x+3037000245"):
            for b in ("y-3037000500", "y+3037000245"):
                self.src.write_text(f"fn f(x:u8,y:u8)=({a})*({b})")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

        # Widening either propagated limit by one must require a proof.
        for expr in ("x*y+4611686018427387904", "x*y-4611686020574871553"):
            self.src.write_text(f"fn f(x:i32,y:i32)={expr}")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        self.compile("fn main(x)=if x == -9223372036854775808 {0} else {x*(-1)}")
        self.result(0, MIN)
        self.result(-MAX, MAX)

    def test_signed_division_ranges(self):
        # Exercise both extreme results and move just past each safe offset.
        for op, lo, hi in (("/7", -((-MIN)//7), MAX//7), ("%7", -6, 6)):
            for offset, step in ((MIN-lo, -1), (MAX-hi, 1)):
                self.compile(f"fn main(x)=x{op}{offset:+}", "--no-solver")
                self.assertNotIn(b"(check-sat)", run("./kern", "smt", self.src).stdout)
                for x in (MIN, -8, -6, 0, 6, 8, MAX):
                    q = abs(x)//7 * (-1 if x < 0 else 1)
                    self.result((q if op == "/7" else x-7*q) + offset, x)
                self.src.write_text(f"fn main(x)=x{op}{offset+step:+}")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

        # The dividend may give a tighter bound than the divisor.
        for expr in ("(x-300)/7-9223372036854775766", "(x-300)%7+9223372036854775807",
                     "(x-300)%500-9223372036854775508",
                     "x%500+9223372036854775552", "(x-128)%500-9223372036854775680"):
            self.src.write_text(f"fn f(x:u8)={expr}")
            run("./kern", "check", self.src, "--no-solver")
        # A single quotient makes the endpoint remainders exact.
        for dividend in ("(x+65535)", "(x-65790)"):
            sign = "+" if "+" in dividend else "-"
            limit = MAX-255 if sign == "+" else -MIN-255
            self.src.write_text(f"fn f(x:u8)={dividend}%65535{sign}{limit}")
            run("./kern", "check", self.src, "--no-solver")
            self.src.write_text(f"fn f(x:u8)={dividend}%65535{sign}{limit+1}")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)
        for expr, expected in (("x/1", MIN), ("x%1", 0), (f"x/{MAX}", -1), (f"x%{MAX}", -1)):
            self.compile(f"fn main(x)={expr}", "--no-solver")
            self.result(expected, MIN)
        for op in ("/", "%"):
            for divisor, error in (("0", b"E31"), ("-1", b"E30"), ("x", b"E31")):
                self.src.write_text(f"fn main(x)=x{op}{divisor}")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(error, run("./kern", "check", self.src, expected=1).stderr)

    def test_variable_divisor_ranges(self):
        for low, high in ((2, 257), (-257, -2), (MIN, MIN+255), (MAX-255, MAX)):
            for op in ("/", "%"):
                self.compile(f"fn main(x,y)=x{op}clamp(y,{low},{high})", "--no-solver")
                self.assertNotIn(b"(check-sat)", run("./kern", "smt", self.src).stdout)
                for x in (MIN, -11, 0, 11, MAX):
                    for d in (low, (low+high)//2, high):
                        q = abs(x)//abs(d) * (-1 if (x < 0) != (d < 0) else 1)
                        self.result(q if op == "/" else x-d*q, x, d)

        # For a variable divisor a fixed quotient still leaves a range of
        # remainders. The four sign combinations must use opposite corners.
        for a, sign, limit in (("x+1000", "+", MAX-555), ("x-1255", "-", -MIN-555)):
            for b in ("y+700", "y-955"):
                text = f"fn f(x:u8,y:u8)=({a})%({b}){sign}"
                self.src.write_text(text + str(limit))
                run("./kern", "check", self.src, "--no-solver")
                self.src.write_text(text + str(limit+1))
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_variable_quotient_limits(self):
        # Check the exact safe offset and the next overflowing one.
        for divisor, low, high in (("y+2", MIN//2, MAX//2), ("y-257", -(MAX//2), -(MIN//2))):
            for limit, step in ((MIN-low, -1), (MAX-high, 1)):
                expr = f"fn f(x,y:u8)=x/({divisor})"
                self.src.write_text(f"{expr}{limit:+}")
                run("./kern", "check", self.src, "--no-solver")
                self.src.write_text(f"{expr}{limit+step:+}")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

        # Addition checks both endpoints, so it cannot detect reversed
        # bounds. Index validation must still reject negative quotients.
        self.src.write_text("fn f(x:u8,y:u8)={let a=[1,2]; a[x/(y-257)]}")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        self.assertIn(b"E20", run("./kern", "check", self.src, expected=1).stderr)

    def test_bounded_remainder_scan(self):
        # The full divisor bound allows 954. All byte pairs reach at
        # most 952. Check the exact threshold and an overflowing edit.
        for a in ("x+65535", "-65535-x"):
            for b in ("y+700", "y-955"):
                sign, limit = ("+", MAX-952) if a.startswith("x") else ("-", -MIN-952)
                expr = f"fn f(x:u8,y:u8)=({a})%({b}){sign}"
                self.src.write_text(expr+str(limit))
                run("./kern", "check", self.src, "--no-solver")
                self.src.write_text(expr+str(limit+1))
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # The dividend magnitude reaches 2^63. The largest remainder
        # occurs far from the first divisor visited by the descending scan.
        expr = f"fn f(x:u8,y:u8)=(x+({MIN}))%(y+65535)-"
        self.src.write_text(expr+str(-MIN-65539))
        run("./kern", "check", self.src, "--no-solver")
        self.src.write_text(expr+str(-MIN-65539+1))
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

    def test_grouped_remainder_limits(self):
        # At 17229 the quotient is 2 and the remainder is 17226.
        # The next smaller divisor changes the quotient to 3.
        for a in (51684, -51684):
            for low, high in ((16972, 17484), (-17484, -16972)):
                limit = MAX-17226 if a > 0 else MIN+17226
                witness = 17229 if low > 0 else -17229
                expr = f"fn main(d)=({a})%clamp(d,{low},{high})"
                self.compile(f"{expr}{limit:+}", "--no-solver")
                self.result(MAX if a > 0 else MIN, witness)
                step = 1 if a > 0 else -1
                self.src.write_text(f"{expr}{limit+step:+}")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # Each pair shares a quotient. Charging a third division per
        # pair would lose the last divisor in this 256-division scan.
        h = 5_000_000_000
        peak, witness = max((h%d, d) for d in range(99745, 100001))
        expr = f"fn main(d)={h}%clamp(d,99745,100000)"
        self.compile(f"{expr}+{MAX-peak}", "--no-solver")
        self.result(MAX, witness)
        self.src.write_text(f"{expr}+{MAX-peak+1}")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # A trillion candidate divisors. The maximum is attained at
        # half the dividend plus one. No iteration over the domain.
        h = 10**12
        expr = f"fn main(d)={h}%clamp(d,1,{h})"
        self.compile(f"{expr}+{MAX-(h//2-1)}", "--no-solver")
        self.result(MAX, h//2+1)
        self.result(MAX-(h//2-1), h)

    def test_remainder_scan_exhaustion(self):
        # The first 256 residues reach only 65025. The unchecked tail
        # still contains a much larger result at divisor 999001.
        h, d = 10**12, 999001
        expr = f"fn main(d)={h}%clamp(d,1,1000000)"
        self.compile(f"{expr}+{MAX-999743}", "--no-solver")
        self.result(h%d+MAX-999743, d)
        self.src.write_text(f"{expr}+{MAX-h%d+1}")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

    def test_remainder_result_contexts(self):
        # At end of input the outer addition still consumes its right
        # operand. A declaration boundary must not lose that range.
        term = "51684%clamp(d,16972,17484)"
        for tail in ("", ";", "\nfn other()=1"):
            self.compile(f"fn main(d)={MAX-17226}+{term}{tail}", "--no-solver")
            self.result(MAX, 17229)
            self.src.write_text(f"fn main(d)={MAX-17225}+{term}{tail}")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        # A direct return still needs both guards, including when followed
        # by another function. No range calculation can waive them.
        for op in ("/", "%"):
            for divisor, code in (("0", b"E31"), ("-1", b"E30")):
                self.src.write_text(f"fn bad(x)=x{op}({divisor})\nfn main()=0")
                self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

    def test_remainder_refinement(self):
        term = "51684%clamp(d,16972,17484)"
        # Adding one is safe with the coarse range. The last operation
        # still needs the exact peak at 17229. Also exercise a nested
        # remainder while the left operand is pending.
        for suffix, peak, args in (
            ("+1", 17227, (17229,)),
            ("-1", 17225, (17229,)),
            ("*2", 34452, (17229,)),
            ("+(200%clamp(x,60,140)+1)", 17326, (17229, 101)),
        ):
            params = "d,x" if len(args) == 2 else "d"
            expr = f"fn main({params})={term}{suffix}"
            self.compile(f"{expr}+{MAX-peak}", "--no-solver")
            self.result(MAX, *args)
            self.src.write_text(f"{expr}+{MAX-peak+1}")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # Both signs require refinement before the final product.
        for sign in (1, -1):
            limit = MAX//17226
            expr = f"fn main(d)=({sign*51684})%clamp(d,16972,17484)*"
            self.compile(expr+str(limit), "--no-solver")
            self.result(sign*17226*limit, 17229)
            self.src.write_text(expr+str(limit+1))
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

    def test_translated_remainder(self):
        # The interval can cross zero during the chain. The adjustment
        # belongs to the original extreme, regardless of its new sign.
        for sign in (1, -1):
            for low, high in ((16972, 17484), (-17484, -16972)):
                d = 17229 if low > 0 else -17229
                term = f"({sign*51684})%clamp(d,{low},{high})"
                # Both operands have a range. Move the original endpoint
                # through zero and back before the final exact offset.
                expr = f"fn main(d,x,y)={term}-({sign*40000})+clamp(x,0,255)-clamp(y,0,255)+({sign*40000})"
                extreme, x, y = (MAX, 255, 0) if sign > 0 else (MIN, 0, 255)
                offset = extreme-sign*(17226+255)
                self.compile(f"{expr}{offset:+}", "--no-solver")
                self.result(extreme, d, x, y)
                self.src.write_text(f"{expr}{offset+sign:+}")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # A later subtraction must not hide overflow in the prefix.
        self.src.write_text(f"fn main(d)=51684%clamp(d,16972,17484)+{MAX-17225}-1")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_scaled_remainder(self):
        for sign in (1, -1):
            for divisor in (1, -1):
                lo, hi = sorted((16972*divisor, 17484*divisor))
                term = f"({sign*51684})%clamp(d,{lo},{hi})"
                for factors, scale in (("*3", 3), ("*(-3)", -3), ("*(-2)*(-3)", 6),
                                       ("*2*(-3)", -6), ("*clamp(d,2,2)", 2)):
                    # Translate through zero and back before tightening.
                    expr = f"fn main(d)={term}{factors}-200000+200000"
                    peak = sign*scale*17226
                    limit, step = (MAX, 1) if peak > 0 else (MIN, -1)
                    self.compile(f"{expr}{limit-peak:+}", "--no-solver")
                    self.result(limit, divisor*17229)
                    self.src.write_text(f"{expr}{limit-peak+step:+}")
                    self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # A variable factor requires the original bound before multiplying.
        term = "51684%clamp(d,16972,17484)"
        self.compile(f"fn main(d,x)={term}*(-2)*clamp(x,-3,4)+{MAX-6*17226}", "--no-solver")
        self.result(MAX, 17229, -3)
        self.compile(f"fn main(d)={term}*(-2)*0+{MAX}", "--no-solver")
        self.result(MAX, 17229)
        # Reject intermediate overflow even if the final product is zero.
        self.src.write_text(f"fn main(d)={term}*(-2)*({MAX//34452+1})*0")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_deferred_product_scans(self):
        # Instrument a separate compiler. A tight result still needs
        # the scanner, even if the preceding products fit as written.
        root = Path.cwd()
        work = self.src.parent
        (work/"src").mkdir()
        source = Path("src/expr.s").read_text()
        label = "scan_remainder:\n"
        self.assertEqual(source.count(label), 1)
        mark = "    mov edi,77\n    mov eax,60\n    syscall\n"
        (work/"src/expr.s").write_text(source.replace(label, label+mark))
        subprocess.run(["as", "--64", "-I", root, root/"src/kern.s", "-o", "probe.o"],
                       cwd=work, check=True, timeout=10)
        subprocess.run(["ld", "-z", "noexecstack", "probe.o", "-o", "probe"],
                       cwd=work, check=True, timeout=10)
        for sign in (1, -1):
            term = f"fn main(d,x)=({sign*10**12})%clamp(d,1,1000000)"
            for factors in ("*clamp(x,1,7)", "*clamp(x,-7,-2)", "*clamp(x,-7,7)",
                            "*clamp(x,-7,1)*clamp(x,-1,1)", "*(-7)*clamp(x,-1,1)"):
                self.src.write_text(term+factors+"+5")
                run(work/"probe", "check", self.src, "--no-solver")
            for offset in (MAX-7*999743, MIN+7*999743):
                self.src.write_text(term+f"*clamp(x,-7,7){offset:+}")
                run(work/"probe", "check", self.src, "--no-solver", expected=77)
                self.compile(self.src.read_text(), "--no-solver")

    def test_variable_remainder_factors(self):
        # Compute the true extrema independently for each factor interval.
        for dividend in (51684, -51684):
            for lo, hi in ((16972, 17484), (-17484, -16972)):
                sign = 1 if dividend > 0 else -1
                for a, b, c, e in ((-4, 3, -3, 5), (0, 3, -8, -5), (-4, -2, -3, -2),
                                    (2, 4, 1, 5), (-1, 0, -5, 9)):
                    expr = (f"fn main(d,x,y)=({dividend})%clamp(d,{lo},{hi})"
                            f"*clamp(x,{a},{b})*clamp(y,{c},{e})-500000+500000")
                    values = [(sign*(abs(dividend)%abs(d))*x*y, d, x, y)
                              for d in range(lo, hi+1) for x in (a,b) for y in (c,e)]
                    for limit, step, pick in ((MAX, 1, max), (MIN, -1, min)):
                        peak, *args = pick(values)
                        if not peak:
                            continue
                        self.compile(f"{expr}{limit-peak:+}", "--no-solver")
                        self.result(limit, *args)
                        self.src.write_text(f"{expr}{limit-peak+step:+}")
                        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)

        # A failed multiplication must retry with the preceding coefficients.
        factor = MAX//(17226*4)
        expr = "fn main(d,x,y)=51684%clamp(d,16972,17484)*clamp(x,-4,3)*clamp(y,1,"
        self.compile(f"{expr}{factor})+1", "--no-solver")
        self.result(-17226*4*factor+1, 17229, -4, factor)
        self.src.write_text(f"{expr}{factor+1})*0")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_remainder_unknown_operand(self):
        # A function result has a logical term but no interval. Tightening
        # the left side must never turn that missing interval into zero.
        for op in ("+", "-", "*"):
            self.src.write_text(f"fn id(x)=x\nfn main(d,x)=51684%clamp(d,16972,17484){op}id(x)")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_branch_bounds(self):
        self.example("array", "--no-solver")
        for x in (MIN, -1, 0, 1, 2, 3, 4, MAX):
            self.result((x+1)**2 if 0 <= x < 4 else 0, x)
        self.example("odd", "--no-solver")
        h = 2**62
        for x in (MIN, -h-1, -h, -1, 0, h-1, h, MAX):
            self.result((2*x+1-MIN) % (2**64)+MIN, x)
        for guard in ("0<=x<3", "3>x>=0", "0<=x && x<=2", "x>-1 && 3>x"):
            self.compile("fn main(x)={let a=[5,6,7]; if "+guard+" {a[x]} else {-1}}", "--no-solver")
            for x in (-1, 0, 2, 3):
                self.result(x+5 if 0 <= x < 3 else -1, x)
        for expr in (
            f"if x<{MAX} {{x+1}} else {{x}}",
            f"if x<={MIN} {{0}} else {{-x}}",
            f"if x!={MIN} {{-x}} else {{0}}",
            f"if {MAX}==x {{0}} else {{x+1}}",
            f"if x=={MIN} {{0}} else {{x%(-1)}}",
            "if x<0 || x>3 {0} else {let a=[1,2,3,4]; a[x]}",
            "if x>=0 {if x<=2 {let a=[1,2,3]; a[x]} else {0}} else {0}",
            "{let y=x; if 0<=y<3 {let a=[1,2,3]; a[x]} else {0}}",
            "1+(if x>0 {1} else {2})",
            "if x==clamp(x,4,9) {x*2} else {0}",
            "if x>0 {100/x} else {0}",
            "if x<0 {-1} else {-(x/2)}",
        ):
            self.compile("fn main(x)="+expr, "--no-solver")
            self.assertNotIn(b"(check-sat)", run("./kern", "smt", self.src).stdout)
        # Both varying operands acquire a bound in each strict comparison.
        for expr in ("if x<y {x+1} else {x}", "if y<=x {y} else {y-1}"):
            self.compile("fn main(x,y)="+expr, "--no-solver")
        self.compile("fn main(x,y)={let a=[1,2,3]; if 0<=x<3 && y==1 {a[y]} else {0}}", "--no-solver")
        self.result(2, 2, 1)
        # A bounded condition buffer must fall back when the root is missing.
        long = " && ".join(["x>=0"]*16+["x<2"])
        self.src.write_text("fn main(x)={let a=[1,2]; if "+long+" {a[x]} else {0}}")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        run("./kern", "check", self.src)

    def test_short_circuit_bounds(self):
        cases = (
            ("int(x>0 && 10/x>1)", lambda x: x > 0 and 10//x > 1),
            ("int(x<=0 || 10/x>1)", lambda x: x <= 0 or 10//x > 1),
            ("int(0<x<10/x)", lambda x: 0 < x < 10//x),
            (f"int(x!={MIN} && -x>=0)", lambda x: x != MIN and -x >= 0),
            ("{let a=[2,4,8]; int(0<=x && x<3 && a[x]==4)}", lambda x: x == 1),
            ("{let a=[2,4,8]; int(x<0 || x>=3 || a[x]==4)}", lambda x: x < 0 or x >= 3 or x == 1),
            ("{let y=x; int(y>0 && (x>3 || 10/x>4))}", lambda x: x > 0 and (x > 3 or 10//x > 4)),
            ("if x>0 && 10/x>1 {20/x} else {0}", lambda x: 20//x if x > 0 and 10//x > 1 else 0),
        )
        for expr, evaluate in cases:
            with self.subTest(expr=expr):
                self.compile("fn main(x)="+expr, "--no-solver")
                self.assertNotIn(b"(check-sat)", run("./kern", "smt", self.src).stdout)
                for x in (MIN, MIN+1, -1, 0, 1, 2, 3, 5, 6, MAX):
                    self.result(int(evaluate(x)), x)
        # When the connective no longer fits, the last recorded comparison
        # cannot serve as a substitute for the entire left operand.
        long = " && ".join(["x>=0"]*16+["x>0", "10/x>1"])
        self.src.write_text("fn main(x)=int("+long+")")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        run("./kern", "check", self.src)

    def test_branch_scope_rejections(self):
        # Every expression has a concrete failing input. Include false
        # conjunctions, true disjunctions, unknown results and escaped aliases.
        cases = {
            "E20": ("if 0<=x<=3 {a[x]} else {0}", "if 0<=x || x<3 {a[x]} else {0}",
                    "if x<0 && x>=3 {0} else {a[x]}", "if !(0<=x<3) {a[x]} else {0}",
                    "if 0<=x<3 {0} else {a[x]}", "if 0<=x<3 || x==4 {a[x]} else {0}",
                    "if 0<=x<3 && y!=1 {a[y]} else {0}",
                    "if 0<=x<3 {a[x]} else {0} + a[x]",
                    "{let z=x; let k=if 0<=z<3 {z} else {0}; k+a[x]}",
                    "if (0<=x<3)==false {a[x]} else {0}",
                    "a[if 0<=x<3 {x} else {3}]",
                    "int(0<=x && x<=3 && a[x]>0)", "int(x<0 || x>3 || a[x]>0)",
                    "int((0<=x || x<3) && a[x]>0)", "int(0<=x<3 && a[x]>0)+a[x]",
                    "int(0<=x<3 && a[y]>0)", "int(0<=x<3 && a[x]>0 || a[x]>1)"),
            "E30": (f"if x<={MAX} {{x+1}} else {{0}}", f"if x!={MIN+1} {{-x}} else {{0}}",
                    f"if {MIN}!=x {{0}} else {{-x}}", "if x==0 {0} else {-x}",
                    "if x<y {y+1} else {0}", "if x>y {y-1} else {0}",
                    "if x>=0 {x} else {0} + 1", "if x<0 {0} else {x+1}",
                    "if x<0 {if x>=-5 {-x} else {-x}} else {0}",
                    "if x<0 {0} else {id(x)} + 1", "if x<0 {0} else {1} + x",
                    f"int(x=={MIN} && -x>0)", f"int(x!={MIN} || -x>0)",
                    f"int(x!={MIN} && -x>0) - x", "int(x<y && y+1>0)"),
            "E31": ("if x>=0 {1/x} else {0}", "if x==0 {1%x} else {0}",
                    "int(x>=0 && 10/x>1)", "int(x<0 || 10%x>1)", "int(0<=x<10/x)",
                    "int(x>0 && 10/x>1) + 1/x", "int((x>0 || x==0) && 1/x>0)",
                    "int(x>0 && (x<3 || 1/x>0) || 1/x>0)"),
        }
        for code, bodies in cases.items():
            for body in bodies:
                args = "x,y" if "y" in body else "x"
                if code == "E20":
                    body = "{let a=[1,2,3]; "+body+"}"
                self.src.write_text(f"fn id(x)=x fn main({args})="+body)
                with self.subTest(expr=body):
                    self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                    self.assertIn(code.encode(), run("./kern", "check", self.src, expected=1).stderr)

    def test_divisor_exclusions(self):
        for op in ("/", "%"):
            def apply(x, d):
                q = abs(x)//abs(d) * (-1 if (x < 0) != (d < 0) else 1)
                return q if op == "/" else x-d*q
            for guard in ("d!=0 && d!=-1", "0!=d && -1!=d", "!(d==0 || d==-1)",
                          "!(!(d!=0) || !(d!=-1))"):
                self.compile(f"fn main(x,d)=if {guard} {{x{op}d}} else {{7}}", "--no-solver")
                self.assertNotIn(b"(check-sat)", run("./kern", "smt", self.src).stdout)
                for x in (MIN, MIN+1, -7, 0, 7, MAX):
                    for d in (MIN, -5, -2, -1, 0, 1, 2, MAX):
                        self.result(7 if d in (-1, 0) else apply(x, d), x, d)
            for expr in (
                "if d!=0 {10@d} else {0}", "if 0==d {0} else {10@d}",
                "if !(d==0 || 10@d==0) {10@d} else {0}",
                "int(d==0 || 10@d>1)", "int(d!=0 && 10@d>1)",
                "{let a=d; if a!=0 {10@d} else {0}}",
                "if d!=0 {if d>=0 {10@d} else {10@d}} else {0}",
                "if d!=0 {if d<=0 {10@d} else {10@d}} else {0}",
                "10@(if d==0 {1} else {d})", "10@(if d<0 {-2} else {3})",
                f"if d!=0 && d!={MIN} {{10@(-d)}} else {{0}}",
                "if d!=-1 && d<0 {-9223372036854775808@d} else {0}",
            ):
                with self.subTest(expr=expr, op=op):
                    self.compile("fn main(d)="+expr.replace("@", op), "--no-solver")
            self.compile(f"fn main(x,d)=if d!=0 && x!={MIN} {{x{op}d}} else {{7}}", "--no-solver")

    def test_split_divisor_extremes(self):
        # With -1 excluded the largest quotient of MIN is 2^62.
        extra = MAX-2**62
        for op, offset, d in (("/", extra, -2), ("%", MAX, MIN)):
            self.compile(f"fn main(d)=if d==0 || d==-1 {{0}} else {{{MIN}{op}d+{offset}}}", "--no-solver")
            self.result(MAX, d)
        self.compile(f"fn main(d)=if d==0 || d==-1 {{0}} else {{{MIN}%d-1}}", "--no-solver")
        self.result(-1, MIN)
        self.compile("fn main(x,d)=if x==d && d!=0 {10/x} else {0}", "--no-solver")
        self.result(5, 2, 2)
        self.result(0, 0, 0)

    def test_divisor_exclusion_scope(self):
        for op in ("/", "%"):
            for code, bodies in (
                (b"E31", ("if d!=0 {10@d} else {10@d}",
                          "if d!=0 {10@d} else {0} + 10@d",
                          "int(d!=0 && 10@d==1) + 10@d",
                          "if !(d!=0) {10@d} else {0}",
                          "10@(if d==0 {0} else {d})",
                          "if d!=-1 {10@d} else {0}",
                          "if d!=0 || x>0 {10@d} else {0}",
                          "{let z=d; if z!=0 {10@x} else {0}}",
                          "if d!=x {10@d} else {0}")),
                (b"E30", ("if d!=0 {x@d} else {0}",
                          "if d!=0 && d!=-2 {x@d} else {0}",
                          "if d!=0 && d!=-1 {x@d} else {if d!=0 {x@d} else {0}}",
                          "x@(if d==0 {1} else {d})",
                          f"if d!=0 && d!=-1 && d!={MIN} {{x@(-d)}} else {{0}}")),
            ):
                for body in bodies:
                    args = "x,d" if "x" in body else "d"
                    self.src.write_text(f"fn main({args})="+body.replace("@", op))
                    with self.subTest(body=body, op=op):
                        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                        self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

    def test_same_value_bounds(self):
        for op, value in (("-", 0), ("/", 1), ("%", 0)):
            for limit, step in ((MIN, -1), (MAX, 1)):
                # The shift keeps both offsets representable.
                shift = -3 if step < 0 else 3
                offset = limit-value-shift
                def source(edit):
                    body = f"x{op}y{shift:+}+({offset+edit})"
                    if op != "-":
                        body = "if y!=0 {"+body+"} else {0}"
                    return "fn main(x)={let y=x; "+body+"}"
                self.compile(source(0), "--no-solver")
                for x in (MIN, -2, -1, 0, 1, 2, MAX):
                    self.result(0 if x == 0 and op != "-" else limit, x)
                self.src.write_text(source(step))
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)
        self.compile("fn id(x)=x fn main(x)={let y=id(x); y-y}", "--no-solver")
        for op in ("/", "%"):
            for d in ("x", "y"):
                args = "x" if d == "x" else "x,y"
                body = f"x{op}{d}" if d == "x" else f"if y!=0 {{x{op}y}} else {{0}}"
                self.src.write_text(f"fn main({args})="+body)
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                code = b"E31" if d == "x" else b"E30"
                self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)
        for body in ("x-y", "{let z=x+1; z-z}"):
            args = "x,y" if "y" in body else "x"
            self.src.write_text(f"fn main({args})="+body)
            self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_small_product_domain(self):
        direct = traps = negated = 0
        for text, sign, unsafe in product_cases():
            self.src.write_text(text)
            result = subprocess.run(["./kern", "check", self.src, "--no-solver"],
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, int(unsafe), (text, result.stderr))
            if unsafe:
                self.assertIn(b"E47", result.stderr, text)
            if sign == 1:
                direct += 1
                traps += int(unsafe)
            else:
                negated += 1
        self.assertEqual((direct, traps, negated), (10609, 6904, 64))

    def test_selection_divisors(self):
        prefix = "fn main(x)={let a=clamp(x,-4,4); "
        for expr in ("min(a,2)", "min(2,a)", "max(a,-2)", "max(-2,a)",
                     "median(a,-2,2)", "median(-2,a,2)", "median(-2,2,a)",
                     "clamp(a,-2,2)", "clamp(-4,a,4)", "clamp(4,-4,a)"):
            for op, unit, sign in (("/", -1, ""), ("%", 1, "-")):
                def source(guard):
                    return prefix + f"if {guard} {{{MIN}{op}{sign}({expr})}} else {{0}}}}"
                self.compile(source(f"a!=0 && a!={unit}"), "--no-solver")
                self.result(0, 0)
                self.result(0, unit)
                self.result(0 if sign else MIN//2, 2)
                self.result(0 if sign else MIN//-2, -2)
                for guard, error in [(f"a!={unit}", b"E31"), ("a!=0", b"E30")]:
                    self.src.write_text(source(guard))
                    self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                    self.assertIn(error, run("./kern", "check", self.src, expected=1).stderr)

    def test_unit_signs(self):
        start = "fn main(x,y)={let p=clamp(x,-5,5); let q=clamp(y,-5,5); "
        for expr, conditions, weakened in [
            ("p*q", "p!=1 && q!=1", "p!=1"),
            ("-(p*q)", "p!=-1 && q!=1", "p!=-1"),
            ("p*q*(-1)", "p!=-1 && q!=1", "q!=1"),
            ("-(p*p)", "p!=-1 && p!=1", "p!=-1"),
            ("-(if p>0 {p} else {q})", "p!=1 && q!=1", "p!=1"),
        ]:
            for op in ("/", "%"):
                def source(guard):
                    return start + f"if p!=0 && q!=0 && {guard} {{{MIN}{op}({expr})}} else {{0}}}}"
                self.compile(source(conditions), "--no-solver")
                self.src.write_text(source(weakened))
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_call_domain_boundaries(self):
        values = (-2147483649, -2147483648, -1, 0, 1, 255, 256, 2147483647, 2147483648)
        for a in values:
            for b in values:
                self.src.write_text(f"fn pair(a:u8,b:i32)=a+b fn main()=pair({a},{b})")
                transcript = run("./kern", "smt", self.src).stdout
                valid = 0 <= a <= 255 and -2147483648 <= b <= 2147483647
                self.assertEqual(transcript.count(b"(check-sat)"), int(not valid), (a, b))
                if not valid:
                    self.assertIn(b"(Pv_pair ", transcript)

    def test_call_argument_domains(self):
        pair = "fn pair(a:u8,b:i32)=a+b "
        self.compile(pair + "fn main(x,y)=pair(bit(x,255),clamp(y,-2147483648,2147483647))",
                     "--no-solver")
        self.result(-2147483648, 0, MIN)
        self.result(2147483902, -1, MAX)
        byte = "fn byte(x:u8)=x "
        self.compile(byte + pair + "fn main(x)=pair(byte(clamp(x,0,255)),byte(255))",
                     "--no-solver")
        self.result(255, MIN)
        self.result(510, MAX)
        for args in ("-1,0", "256,0", "0,-2147483649", "0,2147483648",
                     "x,byte(0)", "byte(0),x", "x%256,0", "bit(x,511),0"):
            param = "x" if "x" in args else ""
            self.src.write_text(byte + pair + f"fn main({param})=pair({args})")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(b"E32", run("./kern", "check", self.src, expected=1).stderr)
        self.src.write_text(byte + "law identity(x:u8)=byte(x)==x")
        self.assertIn(b"(Pv_byte v_x)", run("./kern", "smt", self.src).stdout)
        run("./kern", "check", self.src)

    def test_call_ranges(self):
        self.compile("fn byte(x)=clamp(x,0,255) fn pack(x,y)=byte(x)+256*byte(y) "
                     "fn main(x,y)=65536*pack(x,y)+pack(y,x)", "--no-solver")
        self.result(0x00ffff00, MAX, MIN)
        self.result(0xffffffff, 255, 256)
        self.compile("fn nz(x)=if x==0 {1} else {x} fn main(y)=100/nz(y)", "--no-solver")
        self.result(100, 0)
        self.result(-50, -2)
        for expr, use, expected in [
            ("x/2", "f(x)*2", MIN),
            ("x%10", "f(x)*100", -800),
            ("if x<0 {-2} else {1}", f"{MIN}/f(x)", 2**62),
            ("51684%clamp(x,16972,17484)", "f(x)+1", 51684%16972+1),
        ]:
            self.compile(f"fn f(x)={expr} fn main(x)={use}", "--no-solver")
            self.result(expected, MIN)
        for text, code in [
            ("fn f(x)=x fn main(y)=f(y)+1", b"E30"),
            ("fn f(x)=clamp(x,0,3) fn main(x)={let a=[1,2,3]; a[f(x)]}", b"E20"),
            ("fn f(x)=if x==0 {0} else {x} fn main(y)=100/f(y)", b"E31"),
            (f"fn f(x)=if x<0 {{-1}} else {{1}} fn main(y)={MIN}/f(y)", b"E30"),
            ("fn f(x:u8)=x fn main(y)=f(y)+1", b"E32"),
            ("fn f(x) req x>0=clamp(x,1,3) fn main(y)=100/f(y)", b"E32"),
            ("fn f(x) ens out<0=clamp(x,0,5) fn main(y)=f(y)+1", b"E33"),
            ("fn f(x)=x/2 fn main(x)=f(x)*3", b"E30"),
            ("fn f(x)=x%10 fn main(x)=100/f(x)", b"E31"),
        ]:
            self.src.write_text(text)
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

    def test_requirement_guard(self):
        source = ("fn twice(x) req -100<=x<=100 ens out==x*2 = x*2 "
                  "fn main(y)=twice(clamp(y,-100,100))*3")
        self.compile(source)
        self.result(-600, MIN)
        self.result(600, MAX)
        queries = run("./kern", "smt", self.src).stdout
        self.assertNotIn(b"(fits (*", queries)
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        self.compile("fn pos(x) req x>0 = x fn main(y)=100/pos(max(y,1))")
        self.result(100, MIN)
        self.result(0, MAX)
        self.assertNotIn(b"(distinct 0 ", run("./kern", "smt", self.src).stdout)
        # The conjunction root exceeds the record. Keep the solver fallback.
        long_req = " && ".join(["x<100"]*17)
        self.compile(f"fn f(x) req {long_req} = x+1 fn main()=f(99)")
        self.result(100)
        self.assertIn(b"(fits (+ v_x 1))", run("./kern", "smt", self.src).stdout)

    def test_requirement_guard_misses(self):
        for source, error in [
            ("fn f(x) req x<0 && x>=0 = x+1", b"E37"),
            ("fn f(x) req x>0 = 1/x fn main()=f(0)", b"E32"),
            ("fn f(x) req x<100 ens out==x = x+1", b"E33"),
            ("fn f(x) req x+1>0 = x+1", b"E30"),
            ("fn f(x) req x!=0 || x==0 = 1/x", b"E31"),
            ("fn f(x) req x<100 = x+1 fn g(x)=x+1", b"E30"),
            ("fn f(x) req x<100 = if x<10 {x} else {-x+x*x} fn g(x)=x*x", b"E30"),
        ]:
            with self.subTest(source=source):
                self.src.write_text(source)
                self.assertIn(error, run("./kern", "check", self.src, expected=1).stderr)

    def test_difference_guard(self):
        source = Path("examples/slice_bounds.kn").read_text()
        queries = run("./kern", "smt", "examples/slice_bounds.kn").stdout
        self.assertNotIn(b"(fits (+ v_start v_n))", queries)
        self.assertIn(b"(>= v_out v_start)", queries)
        run("./kern", "check", "examples/slice_bounds.kn", "--strict",
            "--laws", "examples/slice_bounds.laws.kn")
        self.compile(source.replace(" ens out == -1 || (out >= start && out <= cap)", ""),
                     "--no-solver")
        self.result(MAX, MAX, MAX-1, 1)
        self.result(-1, MAX, MAX-1, 2)
        for edge, sign, op, shift in [(MAX, ">=", "<", 1), (MIN, "<=", ">", -1)]:
            start = f"fn main(x,y)=if x{sign}0 && y{sign}0 "
            for expr in ("x+y", "y+x"):
                for test in (f"y{op}={edge}-x", f"y=={edge}-x", f"{edge}-x==y"):
                    self.compile(start + f"&& {test} {{{expr}}} else {{0}}", "--no-solver")
                    self.result(edge, edge-shift, shift)
                    self.result(0, edge, shift)
                self.compile(start + f"&& y{op}{edge}-x {{{expr}+({shift})}} else {{0}}",
                             "--no-solver")
                self.result(edge, edge-2*shift, shift)
                self.result(0, edge-shift, shift)

    def test_difference_eviction(self):
        prefix = f"fn main(x,y)=if x>=0 && y>=0 {{let d={MAX}-x; "
        end = "if y<=d {x+y} else {0}"
        self.compile(prefix + end + "} else {0}", "--no-solver")
        self.result(MAX, MAX-1, 1)
        # Discarding d's identity must fall back to the exact path.
        self.src.write_text(prefix + "if " + " && ".join(
            f"{MAX-i}-x>=0" for i in range(1, 9)) + " {" + end + "} else {0}} else {0}")
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        run("./kern", "check", self.src)

    def test_difference_guard_misses(self):
        start = "fn main(x,y,z)=if x>=0 && y>=0 && z>=0 "
        for body in [
            f"&& y!={MAX}-x {{x+y}} else {{0}}",
            f"&& y>={MAX}-x {{x+y}} else {{0}}",
            f"&& y<={MAX}-z {{x+y}} else {{0}}",
            f"&& z<={MAX}-x {{x+y}} else {{0}}",
            f"&& y<={MAX}-x {{x+y+1}} else {{0}}",
            f"{{if y<={MAX}-x {{0}} else {{x+y}}}} else {{0}}",
            f"{{let a=if y<={MAX}-x {{x+y}} else {{0}}; min(a,x+y)}} else {{0}}",
            f"&& (y<=1 || y<={MAX}-x) {{x+y}} else {{0}}",
        ]:
            self.src.write_text(start + body)
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_translated_exclusions(self):
        for mask in range(8):
            excluded = [v for i, v in enumerate((0, -1, 1)) if mask & (1 << i)]
            guard = " && ".join(f"a!={v}" for v in excluded) or "a>=-5"
            values = [v for v in range(-5, 6) if v not in excluded]
            start = "fn main(x)={let a=clamp(x,-5,5); if " + guard
            for k in range(-3, 4):
                for expr, divisors in [
                    (f"a+({k})", {a+k for a in values}),
                    (f"({k})+a", {k+a for a in values}),
                    (f"a-({k})", {a-k for a in values}),
                    (f"({k})-a", {k-a for a in values}),
                ]:
                    for n, sign in ((100, 1), (MIN, 1), (MIN, -1)):
                        unsafe = 0 in divisors or (n == MIN and -sign in divisors)
                        divisor = f"({expr})" if sign == 1 else f"(-({expr}))"
                        text = start + f" {{{n}/{divisor}}} else {{0}}}}"
                        self.src.write_text(text)
                        p = run("./kern", "check", self.src, "--no-solver", expected=int(unsafe))
                        if unsafe:
                            self.assertIn(b"E47", p.stderr, text)

    def test_distinct_through_equality(self):
        start = ("fn main(x,y,z)={let a=clamp(x,-10,10); let b=clamp(y,-10,10); "
                 "let c=clamp(z,-10,10); ")
        for cond in ("a==b && b!=c", "c!=b && b==a", "a<=b && b<=a && b!=c"):
            self.compile(start + f"if {cond} {{100/(a-c-0)}} else {{0}}}}", "--no-solver")
            self.result(-50, -1, -1, 1)
            self.result(0, 1, 1, 1)
        self.compile(start + f"if a<=c && b==a && b!=c {{{MIN}/(a-c-1)}} else {{0}}}}",
                     "--no-solver")
        self.result(2**62, 0, 0, 1)
        for expr, code in [
            ("if a<=b && b!=c {100/(a-c)} else {0}", b"E31"),
            ("if a==b || b!=c {100/(a-c)} else {0}", b"E31"),
            ("if a==b && b!=c {0} else {100/(a-c)}", b"E31"),
            ("if a==b && b!=c {100/(a-c-1)} else {0}", b"E31"),
            (f"if a==b && b!=c {{{MIN}/(a-c-0)}} else {{0}}", b"E30"),
            ("let t=if a==b && b!=c {a-c} else {0}; t/(a-c)", b"E31"),
        ]:
            self.src.write_text(start + expr + "}")
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

    def test_transitive_differences(self):
        start = ("fn main(x,y,z)={let a=clamp(x,-3,3); let b=clamp(y,-3,3); "
                 "let c=clamp(z,-3,3); ")
        ops = {"<": {-1}, "<=": {-1,0}, "==": {0}, ">=": {0,1}, ">": {1}}
        values = range(-3, 4)
        for left, ls in ops.items():
            for right, rs in ops.items():
                diffs = {a-c for a in values for b in values for c in values
                         if (a>b)-(a<b) in ls and (b>c)-(b<c) in rs}
                for expr, direction in (("a-c", 1), ("c-a", -1)):
                    for numerator in (100, MIN):
                        bad = {0, -direction} if numerator == MIN else {0}
                        unsafe = not diffs.isdisjoint(bad)
                        text = start + f"if a{left}b && b{right}c {{{numerator}/({expr})}} else {{0}}}}"
                        self.src.write_text(text)
                        p = subprocess.run(["./kern", "check", self.src, "--no-solver"],
                                           capture_output=True, timeout=10)
                        self.assertEqual(p.returncode, int(unsafe), (text, diffs, p.stderr))
                        if unsafe:
                            self.assertIn(b"E47", p.stderr)

    def test_long_gap(self):
        names = "abcdef"
        start = "fn main(" + ",".join(names) + ")={"
        start += "".join(f"let v{i}=clamp({n},-100,100); " for i,n in enumerate(names))
        text = start + "if v0<v1<v2<v3<v4<v5 {100/(v5-v0-4)} else {0}}"
        self.compile(text, "--no-solver")
        self.result(100, 0, 1, 2, 3, 4, 5)
        self.src.write_text(text.replace("v2<v3", "v2<=v3"))
        self.assertIn(b"E31", run("./kern", "check", self.src, expected=1).stderr)

    def test_chain_gaps(self):
        start = ("fn main(x,y,z)={let a=clamp(x,-10,10); let b=clamp(y,-10,10); "
                 "let c=clamp(z,-10,10); ")
        for condition in ("a<b<c", "c>b>a", "b<c && a<b", "!(a>=b || b>=c)"):
            self.compile(start + f"if {condition} {{{MIN}/(a-c)}} else {{0}}}}", "--no-solver")
            self.result(2**62, -1, 0, 1)
            self.result(0, 1, 0, 1)
        self.compile(start + "let t=b; if b<c {if a<=t {100/(c-a)} else {0}} else {0}}",
                     "--no-solver")
        self.result(50, -1, 0, 1)
        self.compile(start + "if a<=b && b<=a && a==c {a-c} else {0}}", "--no-solver")
        self.result(0, 1, 1, 1)
        for text, code in [
            (start + "if a!=b && b!=c {100/(a-c)} else {0}}", b"E31"),
            (start + "if a<b || b<c {100/(c-a)} else {0}}", b"E31"),
            (start + "if a<b<c {0} else {100/(a-c)}}", b"E31"),
            (start + f"if a<b<=c {{{MIN}/(a-c)}} else {{0}}}}", b"E30"),
            (start + "let t=if a<b<c {1} else {2}; t/(c-a)}", b"E31"),
            ("fn main(a,b,c)=if a<b<c {c-a} else {0}", b"E30"),
            ("fn main(a,b,c)=if a<b<c {a-c} else {0}", b"E30"),
        ]:
            self.src.write_text(text)
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

    def test_difference_signs(self):
        start = "fn main(x,y)={let a=clamp(x,-3,3); let b=clamp(y,-3,3); "
        for op, signs in (("==", {0}), ("!=", {-1,1}), ("<", {-1}), (">", {1}),
                          ("<=", {-1,0}), (">=", {0,1})):
            for arm in (True, False):
                allowed = signs if arm else {-1,0,1}-signs
                for diff, direction in (("a-b", 1), ("b-a", -1)):
                    possible = {n*direction for n in allowed}
                    def branch(body):
                        yes, no = (body, "0") if arm else ("0", body)
                        return start + f"if a{op}b {{{yes}}} else {{{no}}}}}"
                    for body, safe in [(f"42/({diff})", 0 not in possible),
                                       (f"({diff})+{MAX}", 1 not in possible),
                                       (f"({diff})+({MIN})", -1 not in possible)]:
                        self.src.write_text(branch(body))
                        p = run("./kern", "check", self.src, "--no-solver", expected=int(not safe))
                        if not safe:
                            self.assertIn(b"E47", p.stderr)
                    self.compile(branch(diff), "--no-solver")
                    for x, y in ((-3, 1), (0, 0), (3, -1)):
                        sign = (x > y) - (x < y)
                        self.result((x-y)*direction if sign in allowed else 0, x, y)

    def test_difference_capacity(self):
        start = "fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
        for n in (31, 32, 33):
            text = (start + "if a!=99 {"*n + "if a!=b {100/(a-b)} else {0}"
                    + "} else {0}"*n + "}")
            self.src.write_text(text)
            if n >= 32:
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            else:
                run("./kern", "check", self.src, "--no-solver")
            self.compile(text)
            self.result(50, 3, 1)
            self.result(0, 3, 3)

    def test_difference_scope(self):
        start = "fn main(x,y)={let a=clamp(x,-10,10); let b=clamp(y,-10,10); "
        safe = [
            "fn main(x,y)=if x==y {x-y} else {0}",
            "fn main(x,y)=if x!=y {0} else {y-x}",
            start + "let c=a; if a!=b {10/(b-c)} else {0}}",
            start + "int(a==b || 10/(a-b)>0)}",
            start + "int(a!=b && 10/(a-b)>0)}",
            start + "if a<=b && a!=b {10/(b-a)+1} else {0}}",
            start + "if a<b {if b>0 {10/(a-b)} else {0}} else {0}}",
            "fn main(x)={let a=clamp(x,-100,100); if 7!=a {10/(a-7)} else {0}}",
        ]
        for text in safe:
            self.compile(text, "--no-solver")
        for text, code in [
            (start + "if a!=b {1} else {10/(a-b)}}", b"E31"),
            (start + "if a!=b || a==0 {10/(a-b)} else {0}}", b"E31"),
            (start + "int(a==b && 10/(a-b)>0)}", b"E31"),
            (start + "let t=if a!=b {1} else {2}; t/(a-b)}", b"E31"),
            (start + "if a!=7 {b/(a-6)} else {0}}", b"E31"),
            (start + "if a!=b {10/(a-clamp(b,0,1))} else {0}}", b"E31"),
            (start + f"if a!=b {{{MIN}/(a-b)}} else {{0}}}}", b"E30"),
            ("fn main(x,y)=if x>y {x-y} else {0}", b"E30"),
            ("fn main(x,y)=if x<y {x-y} else {0}", b"E30"),
        ]:
            self.src.write_text(text)
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

    def test_product_divisors(self):
        def unsafe(text, code):
            self.src.write_text(text)
            self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
            self.assertIn(code, run("./kern", "check", self.src, expected=1).stderr)

        for low, high in ((-100, -5), (5, 100)):
            start = f"fn main(x)={{let a=clamp(x,{low},{high}); let b=a; "
            for op in ("/", "%"):
                self.compile(start + f"100{op}(a*b-24)}}", "--no-solver")
                for x in (MIN, -100, -5, 0, 5, 100, MAX):
                    d = min(max(x, low), high)**2 - 24
                    self.result(100//d if op == "/" else 100%d, x)
                unsafe(start + f"100{op}(a*b-25)}}", b"E31")

        square = "fn main(x)={let a=clamp(x,-3037000499,3037000499); if a!=0 {100/(a*a)} else {0}}"
        self.compile(square, "--no-solver")
        for x in (MIN, -3037000499, -2, -1, 0, 1, 2, 3037000499, MAX):
            self.result(100//(x*x) if x else 0, x)
        unsafe(square.replace("a!=0", "a!=1"), b"E31")
        unsafe(square.replace("3037000499", "3037000500"), b"E30")

        start = "fn main(x,y)={let a=clamp(x,-100,100); let b=clamp(y,-100,100); "
        guards = ["a!=0", "b!=0", "a!= -1", "b!= -1"]
        for op in ("/", "%"):
            def guarded(conditions):
                return start + "if " + " && ".join(conditions) + f" {{{MIN}{op}(a*b)}} else {{0}}}}"
            self.compile(guarded(guards), "--no-solver")
            for a in (-100, -2, -1, 0, 1, 3):
                for b in (-3, -1, 0, 1, 2, 100):
                    result = 0
                    if a not in (0, -1) and b not in (0, -1):
                        d = a*b
                        q = abs(MIN)//abs(d) * (-1 if d > 0 else 1)
                        result = q if op == "/" else MIN-q*d
                    self.result(result, a, b)
            for i in range(4):
                unsafe(guarded(guards[:i]+guards[i+1:]), b"E31" if i < 2 else b"E30")
        unsafe(start + "let p=if a!=0 && b!=0 {a*b} else {0}; 100/p}", b"E31")
        unsafe(start + "let p=if a!=0 && b!=0 {a*b} else {1}; p/(a*b)}", b"E31")

    def test_divisor_traps(self):
        for op in ("/", "%"):
            for divisor, error in (("y-255", b"E31"), ("y-128", b"E31"), ("y", b"E31"),
                                   ("y-256", b"E30"), ("-1", b"E30")):
                args = "x" if divisor == "-1" else "x,y:u8"
                self.src.write_text(f"fn f({args})=x{op}({divisor})")
                self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
                self.assertIn(error, run("./kern", "check", self.src, expected=1).stderr)
            # -1 becomes safe once the minimum input is excluded.
            self.src.write_text(f"fn f(x:i32,y:u8)=x{op}(y-256)")
            run("./kern", "check", self.src, "--no-solver")
            self.compile(f"fn main(x)=if x=={MIN} {{0}} else {{x{op}(-1)}}")
            self.result(0, MIN)
            self.result(-MAX if op == "/" else 0, MAX)

    def test_quotient_and_remainder(self):
        for op in ["/", "%"]:
            self.compile(f"fn main(x) = x {op} -7")
            for x in [MIN, -23, -6, 0, 6, 21, MAX]:
                q = abs(x)//7 * (1 if x < 0 else -1)
                self.result(q if op == "/" else x+7*q, x)

    def test_operators(self):
        for op in ["<", "<=", ">", ">=", "==", "!="]:
            self.compile(f"fn main(x) = if x {op} 3 {{ 1 }} else {{ 0 }}")
            for x in [MIN, 2, 3, 4, MAX]:
                expected = {"<": x<3, "<=": x<=3, ">": x>3, ">=": x>=3,
                            "==": x==3, "!=": x!=3}[op]
                self.result(int(expected), x)
        self.compile("fn main(x)=if !(x==0 || 10/x==0) {10/x} else {0}")
        self.result(0, 0)
        self.result(5, 2)
        self.result(0, MAX)

    def test_word_bounds(self):
        for op in ("bor", "bxor"):
            for n in (0, 1, 2, 3, 7, 8, 31, 32, 255, 256, 1 << 62, MAX):
                mask = (1 << n.bit_length()) - 1
                expr = f"{op}(clamp(x,0,{n}),clamp(y,0,{n}))"
                self.compile(f"fn main(x,y)={expr}+{MAX-mask}", "--no-solver")
                high = (mask+1)//2
                self.result(MAX, high, mask-high)
                self.result(MAX-mask, MIN, 0)
            # Combining just the upper endpoints (8 and 8) misses 7 and 8.
            self.src.write_text(f"fn main(x,y)={op}(clamp(x,0,8),clamp(y,0,8))+{MAX-8}")
            self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)
        for expr in ("bit(x,7)", "bit(7,x)", "bit(x,bit(7,15))",
                     'bytes.checked(x,7) "4821c8"', 'asm.checked(x,7) "and rax, rcx"'):
            self.compile(f"fn main(x)={expr}+{MAX-7}", "--no-solver")
            self.result(MAX, -1)
            self.result(MAX-7, MIN)
        self.compile(f"fn main(x)=bnot(bit(x,7))+({MIN+8})", "--no-solver")
        self.result(MIN, -1)
        self.result(MIN+7, 0)
        for expr in ("bnot(x)+1", "bit(x,-1)+1", "bor(x,1)+1", "bxor(x,0)+1"):
            self.src.write_text(f"fn main(x)={expr}")
            self.assertIn(b"E30", run("./kern", "check", self.src, expected=1).stderr)

    def test_fold_domains(self):
        source = ("fn count(n) req 0<=n<=64 ens out==n = "
                  "fold i in n,s=0 inv s==i {s+1} fn main(n)=count(clamp(n,0,64))")
        self.compile(source)
        for n in (MIN, 0, 1, 63, 64, MAX):
            self.result(min(64, max(0, n)), n)
        script = run("./kern", "smt", self.src).stdout
        self.assertNotIn(b"(=> true (<= 0 v_n))", script)
        self.assertNotIn(b"(fits (+ v_s 1))", script)
        for term in (b"(Inv 0 0)", b"(Inv (+ 1 v_i)", b"(= v_out v_n)", b"(Pv_count "):
            self.assertIn(term, script)
        self.assertIn(b"E47", run("./kern", "check", self.src, "--no-solver", expected=1).stderr)
        for edit, error in [
            (source.replace("0<=n", "-1<=n"), b"E41"),
            (source.replace("s=0", "s=1"), b"E42"),
            (source.replace("s+1", "s+2"), b"E43"),
            (source.replace("s==i", "s<=i || i>=0"), b"E30"),
            (source.replace("out==n", "out>n"), b"E33"),
            (source.replace("clamp(n,0,64)", "n"), b"E32"),
        ]:
            with self.subTest(edit=edit):
                self.src.write_text(edit)
                self.assertIn(error, run("./kern", "check", self.src, expected=1).stderr)

    def test_fold_index_scope(self):
        source = ("table items {v\n1\n2\n3\n4\n}\n"
                  "fn f(n) req 0<=n<=4 ens 0<=out<=1 = "
                  "fold i in n,s=0 inv 0<=s<=1 {if items_v[i]==4 {1} else {s}} "
                  "fn main(n)=f(clamp(n,0,4))")
        self.compile(source)
        for n in (0, 1, 3, 4):
            self.result(int(n == 4), n)
        self.assertNotIn(b"(< v_i 4)", run("./kern", "smt", self.src).stdout)
        for edit in (source.replace("n<=4", "n<=5"), source.replace("[i]", "[i+1]"),
                     source.replace("0<=s<=1", "0<=s<=1 && items_v[i]>0")):
            self.src.write_text(edit)
            self.assertIn(b"E20", run("./kern", "check", self.src, expected=1).stderr)

    def test_folds(self):
        self.example("sum")
        self.result(5050)
        self.compile("""fn count(n:u8) ens out==n =
            fold i in n,s={let v=0; v} inv s==i {s+1}
            fn main(x)=if x>=0 && x<=255 {count(x)} else {0}
            law equal(n:u8)=count(n)==n""")
        for n in [0, 1, 127, 255, 256]:
            self.result(n if n <= 255 else 0, n)

    def test_arrays(self):
        self.example("packet")
        for n in [MIN, -2, 0, 1, 2, 3, 4, 5, MAX]:
            self.result(n*22-10 if 1 <= n <= 4 else -1, n)
        self.example("array")
        for n in range(-1, 6):
            self.result((n+1)**2 if 0 <= n < 4 else 0, n)
        self.compile("fn main()={let a=[{let x=2;x},7,4];let b=a;b[0]*100+b[1]*10+b[2]}")
        self.result(274)

    def test_raw(self):
        p = self.example("raw", "--raw")
        self.assertIn(b"outside verification", p.stderr)
        self.result(43, 21)
        self.assertIn(bytes.fromhex("48 01 c0"), self.bin.read_bytes())
        for src in ['raw fn f()=0 fn main()=f()', 'raw fn f()=0 law test()=f()==0',
                    'raw fn f()=bytes(0) "ff 0"', 'raw fn f()=asm(0) "unknown"']:
            self.src.write_text(src)
            run("./kern", "check", self.src, "--raw", expected=1)

    def test_closed_math_and_replay(self):
        for name in ("math", "square"):
            run("./kern", "check", f"examples/{name}.kn")
            smt = run("./kern", "smt", f"examples/{name}.kn").stdout
            solver = ".venv/bin/z3" if os.path.exists(".venv/bin/z3") else "/usr/bin/z3"
            out = subprocess.check_output([solver, "-in"], input=smt, timeout=10)
            self.assertEqual(set(out.split()), {b"unsat"})

    def test_function_calls(self):
        self.compile("""fn less(x,y):bool=x<y
            fn choose(flag:bool,x,y)=if flag {x} else {y}
            fn main(x)={let b=less(x,1); prove b==(x<1); choose(b,3,7)}""")
        self.result(3, 0)
        self.result(7, 1)
        self.compile("fn six() req true = 6 fn main() = six()*7")
        self.result(42)

    def test_elf(self):
        self.example("packet")
        data = self.bin.read_bytes()
        self.assertEqual(data[:6], b"\x7fELF\x02\x01")
        self.assertEqual(struct.unpack_from("<HH", data, 16), (3, 62))
        self.assertEqual(struct.unpack_from("<H", data, 56)[0], 2)
        self.assertEqual(struct.unpack_from("<II", data, 64), (1, 5))
        self.assertEqual(struct.unpack_from("<II", data, 120), (0x6474E551, 6))
        self.assertEqual(struct.unpack_from("<QQ", data, 96), (len(data), len(data)))
        self.assertIn(bytes.fromhex("72 02 0f 0b 0f ae e8 48 8b 84 c5"), data)
        self.example("packet")
        self.assertEqual(self.bin.read_bytes(), data)

    def test_independent_assembly_path(self):
        run("./kern", "check", "examples/square.kn", "--no-solver")
        self.example("square", "--no-solver")
        self.result(55, 55)
        for lhs, rhs in [(0, 255), (255, 255), (256, 0), (-1, 512)]:
            for op in ["<", "<=", ">", ">="]:
                truth = {"<": lhs < rhs, "<=": lhs <= rhs,
                         ">": lhs > rhs, ">=": lhs >= rhs}[op]
                kind = "law" if truth else "never"
                self.src.write_text(f"{kind} compare()={lhs}{op}{rhs}")
                run("./kern", "check", self.src, "--no-solver")
        p = run("./kern", "check", "examples/math.kn", "--no-solver", expected=1)
        self.assertIn(b":2: E47", p.stderr)

    def test_io_guards(self):
        self.src.write_text("fn main()=42")
        self.bin.hardlink_to(self.src)
        p = run("./kern", "build", self.src, "-o", self.bin, expected=1)
        self.assertIn(b"E07", p.stderr)
        self.assertEqual(self.src.read_text(), "fn main()=42")
        p = run("./kern", "check", self.src, "--laws", "examples/square.kn", expected=1)
        self.assertIn(b"E25", p.stderr)
        self.src.write_text("law irrelevant()=1==1")
        p = run("./kern", "check", "examples/clamp.kn", "--laws", self.src, expected=1)
        self.assertIn(b"E46", p.stderr)

    def test_random_arithmetic(self):
        rng = random.Random(13)
        for _ in range(32):
            a, b, c = (rng.randrange(-10000,10000) for _ in range(3))
            self.compile(f"fn main()={{let x={a}; (x-({b}))*({c})+2}}")
            self.result((a-b)*c+2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
