"""Exercise the assembly natural-number checker without an SMT provider."""
import json
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

from session import request, session

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = (ROOT / "examples/induction.kn").read_text()
ADD = "rec plus(x,y)=y|succ(prev) "
TARGETS = (("kern","x86_64", []), ("kern-cross","aarch64", ["qemu-aarch64-static"]))


class Checker(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work / "test.kn"
        self.out = self.work / "program"

    def compile(self, body, code=None, mode="check", flags=(), target=TARGETS[0]):
        self.src.write_text(body)
        tool, arch, _ = target
        cmd = [ROOT/tool, mode, self.src, "--target", arch, "--no-solver", *flags]
        if mode not in ("assumptions","symbols","smt"):
            cmd.append("--json")
        if mode == "build":
            cmd.extend(("-o", self.out))
        run = subprocess.run(cmd, cwd=self.work, capture_output=True, timeout=5)
        self.assertEqual(run.returncode, int(bool(code)), (run.stderr[:400], body[:350]))
        if code:
            self.assertEqual(run.stdout, b"")
            if mode == "smt":
                self.assertIn(code.encode(), run.stderr)
            else:
                row = json.loads(run.stderr)
                self.assertEqual((row["level"],row["code"]), ("error",code), (row,body[:180]))
                expected = flags[flags.index("--laws")+1] if "--laws" in flags else self.src
                self.assertEqual(row["path"],str(expected))
                return row
        return run.stdout

class Induction(Checker):
    def test_example(self):
        for target in TARGETS:
            self.compile(EXAMPLE, target=target)
            manifest = json.loads(self.compile(EXAMPLE, mode="assumptions", target=target))
            self.assertEqual(manifest["source"], EXAMPLE)
            self.assertEqual(manifest["target"], target[1])
            self.assertEqual(manifest["foreign"], [])
            self.assertEqual(manifest["declarations"], [
                dict(kind="law",name=k,direct=[],closure=[])
                for k in ("right_zero","associative","right_step","commutative")])
            symbols = list(map(json.loads, self.compile(EXAMPLE, mode="symbols", target=target).splitlines()))
            self.assertEqual(len(symbols), 15)
            for row in symbols:
                self.assertEqual(row["type"], "bool" if row["kind"]=="law" else "nat")
                self.assertTrue(EXAMPLE[row["byte"]:].startswith(row["name"]))
                self.assertIsNone(row["offset"])
                self.assertIsNone(row["register"])
        self.compile(EXAMPLE, "E29", mode="smt")

    def test_induction_and_rewrites(self):
        self.compile("""nat {
          rec plus(a,b)=b|succ(prev)
          rec times(m,n)=0|plus(n,prev)
          rec pred(x)=0|x
          def twice(y)=plus(y,y)
          law pred_succ(x)=pred(succ(x))==x
          law twice_three()=times(2,3)==twice(3)
          law shift(y,x)=plus(x,succ(y))==succ(plus(x,y)) by x
          law unit(x)=plus(x,0)==x by x
          law commute(x,y)=plus(x,y)==plus(y,x) by x using unit(y),shift(x,y)
        }
        nat { law repeated(a,b)=plus(b,a)==plus(a,b) using commute(b,a) }""")
        # The base binds the recurrence index to zero and the step uses
        # the predecessor. A symbolic head cannot be unfolded by guessing.
        self.compile("nat {rec index(k)=k|k law base()=index(0)==0 law step()=index(4)==3}")
        self.compile("nat {"+ADD+"law bad(x)=plus(x,0)==x}", "E54")
        self.compile(EXAMPLE.replace("right_zero(y), ", ""), "E55")
        self.compile(EXAMPLE.replace(", right_step(y,x)", ""), "E56")

    def test_rejections(self):
        for body,code in (
            ("law no(x)=succ(x)==x by x","E55"),
            ("law no(x)=0==x by x","E56"),
            ("law no(x)=x==x by z","E17"),
            ("law no(x)=x==0 using no(x)","E17"),
            ("law no(x)=x==0 using later(x) law later(y)=y==y","E17"),
            ("law no(x)=x==0 using plus(x,0)","E17"),
            ("law no(x)=x==0 by x using no(x)","E17"),
            ("law yes(x)=x==x law no(x)=yes(x)==0","E17"),
            ("law no(x)=x==prev","E17"),
            ("rec loop(x)=0|loop(x)","E17"),
            ("rec loop(x)=prev|0","E17"),
            ("rec loop()=0|prev","E23"),
            ("def loop(x)=loop(x)","E17"),
            ("def prev(x)=x","E15"),
            ("def f(x,x)=x","E15"),
            ("def f(succ)=succ","E15"),
            ("def f(f)=f","E15"),
            ("def plus(x)=x","E15"),
            ("law f(x,y)=x==x by y","E16"),
            ("law f(x)=x==x law g(x)=0==0 using f(x)","E16"),
            ("law f(x)=succ(x,x)==0","E23"),
            ("law f(x)=plus(x)==0","E23"),
            ("law f(x)=x==x law g(x)=x==x using f()","E23"),
            ("law f(x)=x==x law g(y)=y==0 using f(y)","E54"),
            ("law f(x)=plus(x,0)==x by x law g(x,y)=plus(y,x)==x using f(x)","E54"),
            ("law f(x,y)=plus(x,y)==y by x","E56"),
        ):
            with self.subTest(body=body):
                self.compile("nat {"+ADD+body+"}",code)
        row = self.compile("nat {\n"+ADD+"\n law bad(x)=plus(x,1)==x by x\n}", "E55")
        self.assertEqual(row["line"],3)
        self.compile("fn main(x)=x", "E25", mode="build", flags=("--laws", self.nat_file()))

    def nat_file(self):
        path = self.work / "laws.kn"
        path.write_text(EXAMPLE)
        return path

    def test_separation_and_session(self):
        self.compile(EXAMPLE+"fn main(x)=plus(x,0)", "E22")
        self.compile(EXAMPLE+"law ext(x:nat)=plus(x,0)==x", "E22")
        self.compile("def id(x:nat)=x nat {law ok(y)=id(y)==y}", "E17")
        self.compile("law ext(x)=x==x nat {law ok(y)=y==y using ext(y)}","E17")
        self.compile(EXAMPLE+"law ext(x)=x==0", "E47")
        self.compile("fn nat(prev)=prev fn succ(by)=nat(by) fn main(x)=succ(x)")
        with session(ROOT/"kern-cross", self.work) as proc:
            for source,code in [(EXAMPLE,None), (EXAMPLE.replace("succ(prev)","prev"),"E56"),
                                ("nat {law f(x)=plus(x,0)==x by x}","E17"), (EXAMPLE,None)]:
                self.src.write_text(source)
                reply = request(proc, "check", "test.kn", "--no-solver", error=code)
                self.assertEqual(reply, "rejected" if code else "none")

    def test_erasure_and_publication(self):
        for target in TARGETS:
            for program, flags, args, expected in (
                ("fn main(x)=x",(),["42"],b"42\n"),
                ("task {proc main(){number(1,42);return 0;}}",("--io","--opt"),[],b"42")
            ):
                self.compile(program, mode="build", flags=flags, target=target)
                original = self.out.read_bytes()
                self.compile(EXAMPLE+program, mode="build", flags=flags, target=target)
                self.assertEqual(self.out.read_bytes(), original)
                self.assertEqual(subprocess.check_output([*target[2],self.out,*args], timeout=5), expected)
                bad = EXAMPLE.replace("succ(prev)", "succ(succ(prev))")
                self.compile(bad+program, "E56", "build", flags, target)
                self.assertEqual(self.out.read_bytes(), original)

    def test_budget(self):
        names = [f"a{i}" for i in range(17)]
        for n in (16,17):
            args = ",".join(names[:n])
            body = "".join("plus("+k+"," for k in names[:n])+"0"+")"*n
            self.compile(f"nat {{{ADD}def total({args})={body}}}", "E53" if n==17 else None)
        for n in (32,33):
            hints = ",".join(["ok(x)"]*n)
            self.compile("nat {law ok(x)=x==x law test(x)=x==x using "+hints+"}", "E53" if n==33 else None)
        for term in ("256", "succ("*257+"0"+")"*257, "plus(255,0)"):
            self.compile("nat {"+ADD+"law big()="+term+"==0}","E53")
        # A shared syntax tree can request exponentially many reductions.
        chain = "def f0(x)=x "+" ".join(f"def f{i}(x)=f{i-1}(f{i-1}(x))" for i in range(1,26))
        self.compile("nat {"+chain+" law big(x)=f25(x)==x}","E53")

    def test_generated_equations(self):
        rng = random.Random(48017)
        for n in range(48):
            # Every recurrence has an independent executable interpretation.
            k, initial, step = rng.randrange(13), rng.randrange(6), rng.randrange(5)
            start = rng.choice(["y","x","prev"])
            value = initial
            for x in range(k):
                value = {"x":x, "y":initial, "prev":value}[start] + step
            update = "succ("*step + start + ")"*step
            law = f"rec f(x,y)=y|{update} law case{n}()=f({k},{initial})=="
            self.compile("nat {"+law+str(value)+"}")
            self.compile("nat {"+law+str(value+1)+"}", "E54")


if __name__ == "__main__":
    unittest.main()
