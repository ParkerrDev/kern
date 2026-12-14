"""Compare native refutations and witnesses to the original Z3 path."""
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import unittest

from session import request, session

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ("--order", "--no-solver")
TARGETS = [(ROOT/"kern", ()), (ROOT/"kern-cross", ("--target", "aarch64"))]
LO, HI = -(1 << 63), (1 << 63) - 1


def invoke(*cmd):
    result = subprocess.run(cmd, capture_output=True, timeout=10)
    if result.returncode not in (0, 1):
        raise AssertionError((cmd, result))
    return result.returncode, result.stdout, result.stderr


class Order(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work/"candidate.kn"
        self.laws = self.work/"property.kn"
        self.out = self.work/"program"

    def compare(self, source, error=None, *, laws=None, incomplete=False):
        self.src.write_text(source + "\n")
        args = ["check", self.src]
        if laws is not None:
            self.laws.write_text(laws + "\n")
            args += ["--strict", "--laws", self.laws]
        baseline = invoke(ROOT/"kern", *args)
        if error:
            self.assertEqual(baseline[0], 1, source)
            self.assertIn(error.encode(), baseline[2], source)
        else:
            self.assertEqual(baseline[0], 0, (source, baseline))
        for tool, target in TARGETS:
            result = invoke(tool, *args, *target, *LOCAL)
            if error or incomplete:
                self.assertEqual(result[0], 1, (source, result))
                self.assertIn(b"E47", result[2], source)
                self.assertEqual(invoke(tool, *args, *target, "--order"), baseline)
            else:
                self.assertEqual(result, baseline, source)

    def test_boundaries_and_ties(self):
        for comparison, error in [
            (f">={LO}", None), (f">{LO}", "E34"),
            (f"<={HI}", None), (f"<{HI}", "E34"),
            ("!=0", "E34"), ("==0", "E34"),
        ]:
            self.compare(f"fn main(x)=x\nlaw bound(x)=main(x){comparison}", error)
        for op, error in [(">=", None), (">", "E34")]:
            self.compare(f"fn main(x,y)=max(x,y)\nlaw ties(x,y)=(main(x,y)==x)==(x{op}y)", error)
        self.compare("fn main(x)=x\nnever broken(x)=main(x)<x")
        self.compare("fn main(x)=x\nnever broken(x)=main(x)<=x", "E35")

    def test_unbounded_inputs(self):
        self.compare("law total(x:int,y:int)=x<=y || y<x")
        self.compare(f"law upper(x:int)=x<={HI}", "E34")
        self.compare(f"law lower(x:int)=x>={LO}", "E34")
        self.compare(f"law above(x:int) req x>{HI} = x>0", incomplete=True)

    def test_contracts_and_witnesses(self):
        self.compare("fn main(x)=x\nlaw ok(x) req x>30 && x<40 = main(x)>20")
        self.compare("fn main(x)=x\nlaw bad(x) req x>30 && x<31 = main(x)>20", "E37")
        self.compare("fn part(x) req x!=x = x\nfn main(x)=part(x)", "E37")
        self.compare("fn part(x) ens out>x = x\nfn main(x)=part(x)", "E33")
        self.compare("fn one(x) req x>=0 = x\nfn main(x)=one(x)", "E32")
        self.compare("fn main(x)=min(x,7)", laws="law fix(x)=main(main(x))==main(x)")
        self.compare("fn main(x)=x", "E52", laws="law empty(x)=main(x)==main(x)")
        self.compare("fn main(x)=x", "E52", laws="law empty(x)=main(x)<=9223372036854775807")
        self.compare("fn main(x)=x", "E34", laws="law wrong(x)=main(x)>0")
        self.compare("fn main(x)=x", "E34", laws="law ok(x)=main(x)==x\nlaw wrong(x)=main(x)>x")

    def test_scopes_and_substitution(self):
        self.compare("fn pick(x,y)=if x>y {x} else {y}\n"
                     "fn picker(y,x)=pick(x,pick(y,x))\n"
                     "fn main(x,y)=picker(y,x)\n"
                     "law ok(y,x)=main(x,y)==max(x,y)\nlaw other(x)=main(x,x)==x")
        self.compare("fn diff(x,y)=if x>y {y} else {x}\nfn main(y,x)=diff(y,x)\n"
                     "law same(x,y)=main(x,y)==max(x,y)", "E34")
        self.compare("fn main(x,y)=if x<y {y} else {x}\nlaw left(y,x)=main(x,y)==x", "E34")

    def test_fallback(self):
        # Integer spacing needs Z3. Adjacent literals can have a gap in
        # the abstract order even when no integer can inhabit it.
        self.compare("fn main(x)=x\nnever gap(x)=main(x)>0 && main(x)<1", incomplete=True)
        self.compare("fn main(x)=x\nlaw arith(x)=main(x)+0==x", incomplete=True)
        self.compare("fn main(x)=x\nlaw arith(x)=main(x)*1==x", incomplete=True)
        self.compare("fn main(x)=x+1", "E30")
        self.compare("fn main(x)=1/x", "E31")
        self.compare("fn main(a,b,c,d,e,f)=max(max(max(a,b),max(c,d)),max(e,f))\n"
                     "law many(a,b,c,d,e,f)=main(a,b,c,d,e,f)>=a", incomplete=True)
        many = " && ".join(f"main(x)!={n} || main(x)=={n}" for n in range(25))
        self.compare(f"fn main(x)=x\nlaw many(x)={many}", incomplete=True)

    def test_script_and_images(self):
        for name, inputs, expected in [
            ("examples/clamp", [-3], 0), ("bench/clamp", [101], 100),
            ("bench/median", [HI, LO, -1], -1), ("bench/between", [2, 2, 4], 1)
        ]:
            laws = "examples/laws" if name.startswith("examples/") else name+".laws"
            args = [ROOT/(name+".kn"), "--laws", ROOT/(laws+".kn"), "--strict"]
            for tool, target in TARGETS:
                script = invoke(tool, "smt", *args, *target)
                self.assertEqual(script[0], 0)
                self.assertIn(b"(check-sat)", script[1])
                self.assertEqual(invoke(tool, "smt", *args, *target, *LOCAL), script)
                cmd = (tool, "build", *args, *target, "-o", self.out)
                self.assertEqual(invoke(*cmd)[0], 0)
                image = self.out.read_bytes()
                self.out.unlink()
                self.assertEqual(invoke(*cmd, *LOCAL)[0], 0)
                self.assertEqual(self.out.read_bytes(), image)
                self.assertEqual(invoke(tool, "audit", self.out)[0], 0)
                if not target or shutil.which("qemu-aarch64-static"):
                    prefix = ["qemu-aarch64-static"] if target else []
                    result = invoke(*prefix, self.out, *map(str, inputs))
                    self.assertEqual((result[0], result[1]), (0, f"{expected}\n".encode()))

    def test_fail_closed(self):
        self.src.write_text("fn main(x)=x\nlaw broken(x)=main(x)!=x\n")
        self.out.write_bytes(b"previous")
        cmd = [ROOT/"kern", "build", self.src, "-o", self.out]
        for flags, code in [(LOCAL, b"E47"), (["--order"], b"E34")]:
            self.assertIn(code, invoke(*cmd, *flags)[2])
            self.assertEqual(self.out.read_bytes(), b"previous")
        self.assertIn(b"E00", invoke(*cmd, "--json", "--order", "--order")[2])
        self.src.write_text("fn main(x)=x\nlaw ok(x)=main(x)==x\n")
        self.assertIn(b"E47", invoke(*cmd, "--no-solver")[2])
        with session(ROOT/"kern", self.work) as proc:
            request(proc, "check", self.src.name, *LOCAL, error="E47")

    def test_generated(self):
        rng = random.Random(1759)
        atoms = ["x", "y", "-9", "0", "7", str(LO), str(HI)]
        for op in ["<", ">", "<=", ">=", "==", "!="]:
            for _ in range(4):
                a, b, c, d = rng.choices(atoms, k=4)
                first = f"min(max(x,{a}),{b})"
                last = f"max(min(y,{c}),{d})"
                body = f"if {first}{op}{last} {{ {first} }} else {{ {last} }}"
                alt = f"if !({first}{op}{last}) {{ {last} }} else {{ {first} }}"
                for equal, code in [("==", None), ("!=", "E34")]:
                    self.compare(f"fn main(x,y)={body}\nlaw cmp(x,y)=main(x,y){equal}{alt}", code)


if __name__ == "__main__":
    unittest.main()
