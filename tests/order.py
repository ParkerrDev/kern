"""Compare native refutations and witnesses to the original Z3 path."""
from pathlib import Path
from itertools import product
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

    def test_zero_argument_definitions(self):
        for n in (LO, -1, 0, 5, HI):
            text = f"fn value()={n} fn main()=value() "
            self.compare(text + f"law exact()=main()=={n}")
            self.compare(text + f"law wrong()=main()!={n}", "E34")
        self.compare("def half()=7 fn main()=5 law constant()=main()<half()")
        self.compare("fn cap()=8 fn f(x)=min(x,cap()) law ok(x)=f(x)<=cap()")
        self.compare("fn cap()=8 fn f(x)=min(x,cap()) law wrong(x)=f(x)<cap()", "E34")
        self.compare("fn cap()=8 fn f(x)=min(x,cap()) never all(x)=f(x)==cap()", "E35")
        self.compare("fn a()=1 fn b()=a() fn main()=b() law exact()=main()==1")
        self.compare("fn value() req 1==1 = 1 law ok()=value()==1")
        self.compare("def a():bool=true law ok()=a()")
        self.compare("def a():bool=false law wrong()=a()", "E34")

    def test_unbounded_inputs(self):
        self.compare("law total(x:int,y:int)=x<=y || y<x")
        self.compare(f"law upper(x:int)=x<={HI}", "E34")
        self.compare(f"law lower(x:int)=x>={LO}", "E34")
        self.compare(f"law above(x:int) req x>{HI} = x>0", incomplete=True)

    def test_every_order_around_zero(self):
        # Any weak ordering of a,b,c and 0 has a representative here.
        # Each witness refutes one "never". Check a twin contradiction
        # as well so global fallback cannot make this test pass.
        names = ("a", "b", "c", "0")
        orders = set()
        for values in product(range(-3, 4), repeat=3):
            ranked = sorted(zip((*values, 0), names))
            terms = [a + ("==" if x == y else "<") + b
                     for (x, a), (y, b) in zip(ranked, ranked[1:])]
            orders.add(" && ".join(terms))
        self.assertEqual(len(orders), 75)
        for statement in sorted(orders):
            with self.subTest(statement=statement):
                self.src.write_text(f"never missing(a:int,b:int,c:int)={statement}")
                status, _, err = invoke(ROOT/"kern", "check", self.src)
                self.assertEqual(status, 1)
                self.assertIn(b"E35", err)
                for tool, target in TARGETS:
                    status, _, err = invoke(tool, "check", self.src, *target, *LOCAL)
                    self.assertEqual(status, 1)
                    self.assertIn(b"E47", err)
                self.src.write_text(f"never impossible(a:int,b:int,c:int)=({statement}) && !({statement})")
                for tool, target in TARGETS:
                    self.assertEqual(invoke(tool, "check", self.src, *target, *LOCAL)[0], 0)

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

    def test_strict_premise_challenges(self):
        for claim in (
            "law repeat(x) req main(x)>0 = main(x)>0",
            "never weaker(x) req main(x)>0 = main(x)<0",
            "law nested(x) req main(main(x))==x = x==main(main(x))",
            "law chain(x) req 0<main(x)<10 = main(x)<=10",
            "law mixed(x) req x>0 && main(x)==x = main(x)>0",
        ):
            self.compare("fn main(x)=x", "E52", laws=claim)
        self.compare("fn main()=1", "E52", laws="law repeated() req main()==1 = main()!=0")
        self.compare("fn main(x)=x", laws="law stronger(x) req main(x)>0 = main(x)==x")
        self.compare("fn main(x)=x", laws="law paired(x,y) req main(x)<main(y) = main(x)==x")
        self.compare("fn main(x)=x", "E37", laws="law impossible(x) req main(x)<x = main(x)==x")

    def test_strict_sign_implications(self):
        # Comparisons against zero partition every signed word by sign.
        # Identity reaches every class. A true implication is therefore
        # already forced by the premise, for every possible replacement.
        signs = {"<": {-1}, "<=": {-1, 0}, "==": {0}, "!=": {-1, 1},
                 ">=": {0, 1}, ">": {1}}
        self.src.write_text("fn main(x)=x")
        for left, right in product(signs, repeat=2):
            self.laws.write_text(f"law sign(x) req main(x){left}0 = main(x){right}0")
            result = invoke(ROOT/"kern", "check", self.src, "--strict", "--laws", self.laws)
            expected = b"E52" if signs[left] <= signs[right] else b"E34"
            self.assertEqual(result[0], 1, (left, right))
            self.assertIn(expected, result[2], (left, right))

    def test_strict_tuple_witnesses(self):
        # Only one coordinate differs. Both values are nonzero, so the
        # first-argument zero test and all constant replacements agree.
        for width in range(1, 9):
            names = [f"x{i}" for i in range(width)]
            guard = " && ".join(f"{x}==0" for x in names)
            program = f"fn main({','.join(names)})=if {guard} {{0}} else {{0}}"
            args = ["17"]*width
            left = f"main({','.join(args)})"
            for position in range(width):
                other = args.copy()
                other[position] = "19"
                right = f"main({','.join(other)})"
                with self.subTest(width=width, position=position):
                    self.compare(program, laws=f"law forward()={left}<={right} "
                                               f"law reverse()={left}>={right}")
            self.compare(program, "E52", laws=f"law equal()={left}=={left}")
        self.compare("fn main(x,y)=if y>0 {x} else {x}",
                     laws="law same(x,a,b)=main(x,a)==main(x,b)")
        self.compare("fn main(x)=x", laws="law nested()=main(main(17))==main(17)")
        self.compare("fn main()=7", laws="law exact()=main()==7")
        self.compare("fn main()=0", laws="never nonzero()=main()!=0")
        self.compare("fn main()=7", "E52", laws="law equal()=main()==main()")
        self.compare("fn main()=7", "E34", laws="law wrong()=main()==8")

    def test_strict_tuple_images(self):
        tool = ROOT/"kern-cross"
        for source, claim in [
            ("fn main()=7", "law exact()=main()==7"),
            ("fn main(x,y)=if y>0 {x} else {x}", "law same(x,a,b)=main(x,a)==main(x,b)"),
            ("fn main(x)=x", "law nested()=main(main(17))==main(17)"),
        ]:
            self.src.write_text(source)
            self.laws.write_text(claim)
            for arch in ("x86_64", "aarch64", "wasm32"):
                args = [self.src, "--target", arch, "--strict", "--laws", self.laws]
                script = invoke(tool, "smt", *args)
                self.assertEqual(script[0], 0)
                self.assertIn(b"Wv_main", script[1])
                self.assertEqual(invoke(tool, "smt", *args, *LOCAL), script)
                cmd = (tool, "build", *args, "-o", self.out)
                self.assertEqual(invoke(*cmd)[0], 0)
                image = self.out.read_bytes()
                self.out.unlink()
                self.assertEqual(invoke(*cmd, *LOCAL)[0], 0)
                self.assertEqual(self.out.read_bytes(), image)

    def test_strict_domain_budget(self):
        # A negative or a value above one must be tried for these bounds.
        # Repeating overlapping neighborhoods exhausted the fixed budget.
        program = "fn main(a,b,c,d)=if a>0 && b>0 && c>0 && d>0 {1} else {0}"
        for op in (">=0", "<=1"):
            self.compare(program, laws=f"law bound(a,b,c,d)=main(a,b,c,d){op}")
        self.compare("fn main()=1", laws=f"law top()=main()!={HI}")
        self.compare("fn main()=1", laws=f"law bottom()=main()!={LO}")

    def test_strict_tuple_consistency(self):
        program = "fn main(x,y)=min(x,y)"
        for law in (
            "law equal(x,y) req x==y = main(17,x)==main(17,y)",
            "law repeat(x) req main(17,x)>0 = main(17,x)>0",
            "law repeat(x) req main(17,x)==main(19,x) = main(19,x)==main(17,x)",
            "law nested(x)=main(17,main(19,x))==main(17,main(19,x))",
            "law return_to_first(x)=main(17,x)==main(19,x) || main(17,x)==main(17,x)",
        ):
            self.compare(program, "E52", laws=law)
        # Empty tuples must use the same value in the premise and body.
        self.compare("fn main()=0", "E52", laws="law same() req main()==0 = main()==0")
        self.compare("fn main()=7", laws="law stronger() req main()>5 = main()==7")
        self.compare("fn main(x)=x", "E34", laws="law bad()=main(17)==main(19)")

    def test_scopes_and_substitution(self):
        self.compare("fn pick(x,y)=if x>y {x} else {y}\n"
                     "fn picker(y,x)=pick(x,pick(y,x))\n"
                     "fn main(x,y)=picker(y,x)\n"
                     "law ok(y,x)=main(x,y)==max(x,y)\nlaw other(x)=main(x,x)==x")
        self.compare("fn diff(x,y)=if x>y {y} else {x}\nfn main(y,x)=diff(y,x)\n"
                     "law same(x,y)=main(x,y)==max(x,y)", "E34")
        self.compare("fn main(x,y)=if x<y {y} else {x}\nlaw left(y,x)=main(x,y)==x", "E34")

    def test_chains_and_medians(self):
        for left, right in product(("<", ">", "<=", ">="), repeat=2):
            self.compare(f"law pair(a:int,b:int,c:int) = a{left}b{right}c == (a{left}b && b{right}c)")
        self.compare("law zigzag(a,b,c,d)=a<b>=c>d == (a<b && b>=c && c>d)")
        self.compare("fn main(a,b,c)=median(a,b,c)",
                     laws="law center(a,b,c)=main(a,b,c)==min(max(a,b),max(min(a,b),c))")
        self.compare("law bounds(a:int,b:int,c:int)=min(a,b)<=median(a,b,c)<=max(a,b)")
        self.compare("law wrong(a,b,c)=min(a,b)<median(a,b,c)<=max(a,b)", "E34")
        self.compare("fn main(x)=x", "E52", laws="law empty(x)=x<=main(x)<=x || main(x)!=x")
        self.compare("fn median(a,b,c)=max(max(a,b),c)\nfn main(x)=median(x,1,3)\nlaw user(x)=main(x)==max(x,3)")

    def test_checked_clamp_and_explicit_conversion(self):
        self.compare("fn main(x)=clamp(x,0,100)",
                     laws="law bounded(x)=main(x)==if x<0 {0} else {if x>100 {100} else {x}}")
        self.compare("fn main(a,b,c)=int(a<=b<=c)",
                     laws="law inside(a,b,c)=main(a,b,c)==if a<=b && b<=c {1} else {0}")
        self.compare("fn main(x,y)=clamp(x,x,y)", "E32")
        self.compare("fn main(x)=clamp(x,2,1)", "E32")
        self.compare("fn main(x,y)=if x<=y {clamp(1,x,y)} else {clamp(1,y,x)}\n"
                     "law middle(x,y)=main(x,y)==median(1,x,y)")
        self.compare("law wide(x:int,y:int) req x<=y = x<=clamp(0,x,y)<=y")
        self.compare("law wrong(x)=int(x<0)==1", "E34")
        self.compare("fn clamp(x)=x\nfn int(x)=x\nfn main(x)=int(clamp(x))\nlaw same(x)=main(x)==x")
        self.src.write_text("fn main(x)=clamp(x,-1,1)+int(x==0)")
        self.assertEqual(invoke(ROOT/"kern", "check", self.src, "--no-solver")[0], 0)
        for tool, target in TARGETS:
            images = []
            for body in ("clamp(x,-1,1)", "min(max(x,-1),1)"):
                self.src.write_text(f"fn main(x)={body}")
                self.assertEqual(invoke(tool, "build", self.src, *target, "-o", self.out)[0], 0)
                images.append(self.out.read_bytes())
            self.assertEqual(*images)

    def test_chain_guards_and_types(self):
        for source, error in [
            ("fn main(x)=if 0<=x<10/x {1} else {0}", b"E31"),
            ("fn main(x)=if 0<x<x+1 {1} else {0}", b"E30"),
            ("fn main(x)=if (0<x)<1 {1} else {0}", b"E12"),
            ("fn main(x)=if 0<x<true {1} else {0}", b"E12"),
            ("fn main(x)=median(x,false,3)", b"E10"),
            ("fn main(x)=clamp(true,x,3)", b"E10"),
            ("fn main(x)=clamp(x,false,3)", b"E10"),
            ("fn main(x)=clamp(x,0,true)", b"E10"),
            ("fn main(x)=int(x)", b"E11"),
            ("fn main(x)=int(x<=0) + 9223372036854775807", b"E30"),
            ("fn main(x)=int(0<=x<10/x)", b"E31"),
            ("fn main(x)=median(x,x,0)+1", b"E30"),
            ("fn main(x)=if x" + "<x"*140 + " {1} else {0}", b"E01"),
        ]:
            self.src.write_text(source)
            status, _, err = invoke(ROOT/"kern", "check", self.src)
            self.assertEqual(status, 1, source)
            self.assertIn(error, err, source)
        self.src.write_text("fn main(x)=median(x,1,2)+1")
        self.assertEqual(invoke(ROOT/"kern", "check", self.src, "--no-solver")[0], 0)

    def test_native_chains(self):
        # A false prefix must skip the division. The final addition must
        # still see a balanced word stack on every early exit.
        for source, cases in [
            ("fn yes(x):bool=x>0\nfn main(x)=int(yes(x) && 0<x<=10/x)+int(!yes(x))+int(false)+int(true)",
             [((x,), int(0<x<=10//x)+int(x<=0)+1) for x in (LO,-1,0,1,2,3,4,10,HI)]),
            ("fn main(x,a,b)=clamp(x,min(a,b),max(a,b))",
             [((x,a,b), sorted((x,a,b))[1]) for x,a,b in product((LO,-1,0,1,HI), repeat=3)]),
            ("fn main(x)=7 + if 0<x<=10/x<11 {1} else {0}",
             [((x,), 7+int(0<x<=10//x<11)) for x in (LO,-1,0,1,2,3,4,10,HI)]),
            ("fn mid(a,b,c)=median(a,b,c)\n"
             "fn main(a,b,c)=if a<=mid(a,b,c)<c>=b || a==c {mid(a,b,c)} else {a}",
             [((a,b,c), m if a<=m<c>=b or a==c else a)
              for a,b,c in product((LO,-1,0,1,HI), repeat=3) for m in [sorted((a,b,c))[1]]]),
        ]:
            self.src.write_text(source)
            for tool, target in TARGETS:
                status, _, err = invoke(tool, "build", self.src, *target, "-o", self.out)
                self.assertEqual(status, 0, err)
                if target and not shutil.which("qemu-aarch64-static"):
                    continue
                prefix = ["qemu-aarch64-static"] if target else []
                for args, expected in cases:
                    with self.subTest(target=target, args=args):
                        self.assertEqual(invoke(*prefix, self.out, *map(str, args)),
                                         (0, f"{expected}\n".encode(), b""))

    def test_integer_gaps(self):
        for lo in (LO, -12, -1, 0, 8, HI-1):
            hi = lo + 1
            self.compare(f"never gap(x:int)={lo}<x<{hi}")
            self.compare(f"never left(x:int)={lo}<=x<{hi}", "E35")
            self.compare(f"never right(x:int)={lo}<x<={hi}", "E35")
        self.compare("never gap(x:int,y:int)=0<x<1 || 8<y<9")
        self.compare("never gap(x:int,y:int)=0<x<1 || 8<y<10", "E35")
        self.compare(f"never unbounded(x:int)=x>{HI}", "E35")
        self.compare(f"never unbounded(x:int)=x<{LO}", "E35")
        self.compare("never gap(x:int,y:int)=0<x<y<2")

    def test_gap_capacity(self):
        for width in range(2, 5):
            names = "abcd"[:width]
            args = ",".join(x+":int" for x in names)
            for lo in (LO, -2, 0, HI-width-1):
                chain = f"never crowded({args})={lo}<{'<'.join(names)}<"
                self.compare(chain + str(lo+width))
                self.compare(chain + str(lo+width+1), "E35")
        self.compare(f"never span(x:int,y:int)={LO}<x<y<{HI}", "E35")
        self.compare(f"never above(x:int,y:int)={HI}<x<y", "E35")
        self.compare(f"never below(x:int,y:int)=x<y<{LO}", "E35")
        self.compare("never split(x:int,y:int,z:int)=0<x<2 && 2<y<4 && y==z", "E35")
        self.compare("law pair(x:int,y:int) req 0<x<y<3 = x==1 && y==2")

    def test_required_bounds(self):
        # Reverse order needs several passes. Equality at the final
        # bound must remain reachable, including at the signed limits.
        args = ",".join(x+":int" for x in "abcdefgh")
        for lo in (LO, -4, 0, HI-9):
            for extra in (0, 1):
                hi = lo+8+extra
                for expr in (f"{lo}<a<b<c<d<e<f<g<h<{hi}",
                             f"{hi}>h>g>f>e>d>c>b>a>{lo}",
                             f"{hi-1}>=h>g>f>e>d>c>b>a>{lo}"):
                    self.compare(f"never chain({args})={expr}", "E35" if extra else None)
        self.compare(f"never above(x:int,y:int)={HI}<x<y", "E35")
        self.compare(f"never below(x:int,y:int)=x<y<{LO}", "E35")
        self.compare("never branch(a:int,b:int)=0<a<b<2 || b==2", "E35")
        self.compare("never branch(a:int,b:int)=!(0<a && a<b && b<2)", "E35")
        self.compare("never choose(a:int,b:int)=if a<b {0<a<b<2}else{a==b}", "E35")
        self.compare("never first(a:int,b:int)=0<a<b<2 "
                     "never second(a:int,b:int)=0<a<b<3", "E35")
        self.compare(f"law open({args})=a<=0 || a>=b || b>=c || c>=d || "
                     "d>=e || e>=f || f>=g || g>=h || h>=8")
        self.compare(f"law open({args})=a<=0 || a>=b || b>=c || c>=d || "
                     "d>=e || e>=f || f>=g || g>=h || h>=9", "E34")

    def test_bound_polarity(self):
        for op, reverse in (("<", ">"), ("<=", ">="), (">", "<"), (">=", "<=")):
            for left, right in ((1, 1), (1, 2), (2, 1)):
                # Pin the two inputs with weak bounds. Test both truth
                # values of the edge against the concrete Python relation.
                fixed = f"{left}<=a<={left} && {right}<=b<={right}"
                truth = {"<": left < right, "<=": left <= right,
                         ">": left > right, ">=": left >= right}[op]
                for expr, reachable in ((f"a{op}b", truth), (f"!(b{reverse}a)", not truth)):
                    self.compare(f"never edge(a:int,b:int)={fixed} && {expr}",
                                 "E35" if reachable else None)
        # Selected terms are not atomic bounds. Keep exercising the
        # rank search even when literal propagation handles simple gaps.
        self.compare("never gap(x:int,y:int)=0<min(x,x)<max(y,y)<2")
        self.compare("never gap(x:int,y:int)=0<min(x,x)<max(y,y)<3", "E35")

    def test_gap_orders(self):
        # Compare every weak ordering of three inputs with finite integer tuples.
        pairs = ((0, 1), (0, 2), (1, 2))

        def relations(values):
            return tuple("<" if values[i] < values[j] else ">" if values[i] > values[j]
                         else "==" for i, j in pairs)

        names = "abc"
        orders = {relations(t) for t in product(range(3), repeat=3)}
        self.assertEqual(len(orders), 13)
        for hi in (2, 3, 4):
            possible = {relations(t) for t in product(range(1, hi), repeat=3)}
            bounds = [f"0<{x}<{hi}" for x in names]
            for order in sorted(orders):
                tests = [names[i]+op+names[j] for (i, j), op in zip(pairs, order)]
                src = "never arrange(a:int,b:int,c:int)=" + " && ".join(bounds+tests)
                self.compare(src, "E35" if order in possible else None)

    def test_lookup_choices(self):
        for size in (1, 3, 8, 22, 23, 256):
            body = " ".join("0" for _ in range(size))
            self.compare(f"list a{{{body}}} law first()=a[0]==0", incomplete=size>22)
        self.compare("list a{1 -2} fn main(i)=a[i]", "E20")
        self.compare("list a{1 -2} never bad()=a[1]==-2", "E35")
        self.compare("list a{7 -2 1} fn main(i)=if 0<=i<3 {a[i]}else{0} "
                     "law middle()=main(1)==-2")
        self.compare("list a{7 -2 1} fn main(i)=if 0<=i<3 {a[i]}else{0} "
                     "law middle()=main(1)==1", "E34")

    def test_integer_constant_arithmetic(self):
        for expr, expected in (("2*3", 6), ("2-7", -5), ("-3*(-4+7)", -9),
                               ("(2+3)*(4-9)", -25), (f"{LO}-(-1)", LO+1),
                               (f"{HI}+({LO}+1)", 0)):
            self.compare(f"law right()={expr}=={expected}")
            self.compare(f"law wrong()={expr}=={expected+1}", "E34")
        for expr in (f"{HI}+1", f"{LO}-1", f"-1*{LO}", f"{HI}*{HI}"):
            self.compare(f"law big()={expr}=={expr}", incomplete=True)
        self.compare(f"law wrap()={HI}+1=={LO}", "E34")
        self.compare(f"law wrap()={LO}-1=={HI}", "E34")
        self.compare(f"law wrap()={LO}*(-1)=={LO}", "E34")
        self.compare("law rank(x)=2-x==2-x", incomplete=True)
        self.compare("law rank(x)=max(x,3)*2==max(x,3)*2", incomplete=True)
        self.compare("law rank(x)=3+min(x,4)==min(x,4)+3", incomplete=True)

    def test_selection_bounds(self):
        args = "a,b,c,d,e,f"
        call = f"main({args})"
        for op, weak, strict in (("max", ">=", ">"), ("min", "<=", "<")):
            body = f"{op}({op}({op}(a,b),{op}(c,d)),{op}(e,f))"
            for name in args.split(","):
                src = f"fn {call}={body}\nlaw many({args})={call}"
                self.compare(src + weak + name)
                self.compare(src + strict + name, "E34")
        for body, bound in (
            ("if a<b {max(a,max(c,d))}else{max(a,max(e,f))}", "a"),
            ("median(max(a,b),max(a,c),max(d,max(e,f)))", "a"),
            ("max(max(a,b),max(c,d))", "min(a,min(e,f))"),
        ):
            src = f"law bound({args})={body}>={bound}"
            self.compare(src)
            self.compare(src.replace(">=", ">"), "E34")
        for body in ("if a<b {max(a,c)}else{max(d,max(e,f))}",
                     "median(max(a,b),c,max(d,max(e,f)))"):
            self.compare(f"law broken({args})={body}>=a", "E34")
        self.compare(f"fn {call}=max(max(max(a,b),max(c,d)),max(e,f))\n"
                     f"law missing(a,b,c,d,e,f:int)={call}>=a", "E32")

    def test_selection_folds(self):
        for size in range(4, 9):
            names = "abcdefgh"[:size]
            args = ",".join(names)
            for op, weak, strict in (("max", ">=", ">"), ("min", "<=", "<")):
                body = names[0]
                for name in names[1:]:
                    body = f"{op}({body},{name})"
                source = f"fn main({args})={body}\nlaw bound({args})=main({args})"
                for name in names:
                    self.compare(source + weak + name)
                    self.compare(source + strict + name, "E34")

    def test_selection_positions(self):
        args = "a,b,c,d,e,f,g,h"
        for pos, name in enumerate(args.split(",")):
            rest = [x for x in args.split(",") if x != name]
            tail = "max(" * 6 + rest[0] + "".join("," + x + ")" for x in rest[1:])
            terms = [f"max({name},1)", f"max({name},2)", tail]
            shift = pos % 3
            expr = "median(" + ",".join(terms[shift:]+terms[:shift]) + ")"
            self.compare(f"law pick({args})={expr}>={name}")
            self.compare(f"law pick({args})={expr}>{name}", "E34")

    def test_threshold_identities(self):
        args = "a,b,c,d,e,f"
        body = "max(max(max(a,b),max(c,d)),max(e,f))"
        prefix = f"fn main({args})={body}\nlaw many({args})=main({args})=="
        self.compare(prefix + body)
        self.compare(prefix + "max(max(a,max(f,c)),max(d,max(e,b)))")
        self.compare(prefix + body.replace("max(a,b)", "min(a,b)"), "E34")
        self.compare(prefix + f"if a<b {{main({args})}}else{{main({args})}}")
        for n in range(4, 9):
            names = "abcdefgh"[:n]
            params = ",".join(x+":int" for x in names)
            left, right = names[0], names[-1]
            for x in names[1:]:
                left = f"min({left},{x})"
            for x in names[-2::-1]:
                right = f"min({right},{x})"
            self.compare(f"never diff({params})={left}!={right}")
            self.compare(f"law spread({params})=max({left},0)==max(0,{right})")
        # Do not transfer integer identities to Boolean comparisons.
        self.compare("law bool(a,b,c,d)=(a<b)==(c<d)", "E34")
        for k in (LO, -3, 0, HI-1):
            self.compare(f"law cap(a:int,b:int,c:int,d:int)=median(min(a,b),max(c,d),{k})"
                         f"==max(min(min(a,b),max(c,d)),min(max(min(a,b),max(c,d)),{k}))")
            self.compare(f"law off(a:int,b:int,c:int,d:int)=median(min(a,b),max(c,d),{k})"
                         f"==median(min(a,b),max(c,d),{k+1})", "E34")
        for op, limit in (("max", LO), ("min", HI)):
            self.compare(f"law outside(a:int,b:int,c:int,d:int)=min(min(a,b),min(c,d))"
                         f"=={op}(min(min(a,b),min(c,d)),{limit})", "E34")

    def test_threshold_choices(self):
        args = "a,b,c,d,e,f,g,h"
        tail = "max(max(c,d),max(max(e,f),max(g,h)))"
        prefix = f"fn main({args})=max(max(a,b),{tail})\nlaw pick({args})=main({args})=="
        for op in ("<", "<=", ">", ">=", "==", "!="):
            yes, no = ("b", "a") if op in ("<", "<=") else ("a", "b")
            if op in ("==", "!="):
                # At equality the two inputs are interchangeable.
                if op == "==":
                    yes, no = "a", "max(a,b)"
                else:
                    yes, no = "max(a,b)", "a"
            expr = f"if a{op}b {{max({yes},{tail})}}else{{max({no},{tail})}}"
            self.compare(prefix + expr)
            self.compare(prefix + expr.replace("max(g,h)", "min(g,h)"), "E34")
        self.compare(prefix + f"if a<b && c<d {{main({args})}}else{{main({args})}}")
        # The last two inputs change between words, not within a word.
        self.compare(prefix + "max(max(max(a,b),max(c,d)),"
                     "max(max(e,f),if g<h {h}else{g}))")
        self.compare(prefix + "max(max(max(a,b),max(c,d)),"
                     "max(max(e,f),if g<h {g}else{h}))", "E34")
        nested = f"if a<b {{if b<{tail} {{{tail}}}else{{b}}}}else{{max(a,{tail})}}"
        self.compare(prefix + nested)
        self.compare(f"law pick({args})=min(min(a,b),{tail})=="
                     f"if min(a,b)>{tail} {{{tail}}}else{{min(a,b)}}")

    def test_threshold_unknown_guards(self):
        # Distinct values can both be below a cut. Collapsing the guard
        # to a comparison of its bits would certify these false identities.
        for op in ("<", ">", "!=", "<=", ">=", "=="):
            base = "max(a,b)"
            other = "max(max(a,b),max(c,d))"
            yes, no = (other, base) if op in ("<", ">", "!=") else (base, other)
            self.compare(f"law bad(a,b,c,d)={base}==if a{op}b {{{yes}}}else{{{no}}}", "E34")
        self.compare("law bad(a,b,c,d)=a==if (a<b)==(c<d) {a}else{b}", "E34")
        self.compare("law bad(a,b,c,d)=a==if a<b && c<d {a}else{b}", "E34")
        self.compare("law opaque(a,b,c,d,e,f)=if a<b {max(c,d)}else{min(e,f)}"
                     "==if b>a {max(c,d)}else{min(e,f)}")
        self.compare("law opaque(a,b,c,d,e,f)=if a<b {max(c,d)}else{min(e,f)}"
                     "==if b>a {max(max(c,d),c)}else{min(e,f)}")

    def test_matching_guards(self):
        for op, reverse, opposite in (("<", ">", ">="), (">", "<", "<="),
                                      ("<=", ">=", ">"), (">=", "<=", "<"),
                                      ("==", "==", "!="), ("!=", "!=", "==")):
            prefix = f"law same(a,b,c,d,e,f)=(if a{op}b {{max(c,d)}}else{{min(e,f)}})=="
            self.compare(prefix + f"if b{reverse}a {{max(d,c)}}else{{min(f,e)}}")
            self.compare(prefix + f"if a{opposite}b {{min(f,e)}}else{{max(d,c)}}")
            self.compare(prefix + f"if !(a{op}b) {{min(e,f)}}else{{max(c,d)}}")
            self.compare(prefix + f"if a{opposite}b {{max(c,d)}}else{{min(e,f)}}", "E34")
            self.compare(prefix + f"if b{reverse}a {{max(d,c)}}else{{max(e,f)}}", "E34")
        prefix = "law nested(a,b,c,d,e,f)=(if a<b && c<d {median(a,e,f)}else{b})=="
        self.compare(prefix + "if d>c && b>a {median(a,e,f)}else{b}")
        for bad in ("if d>c || b>a {median(a,e,f)}else{b}",
                    "if d>c && b>a {median(a,e,b)}else{b}",
                    "if d>c && b>a {median(a,e,f)}else{a}",
                    "if d>=c && b>a {median(a,e,f)}else{b}"):
            self.compare(prefix + bad, "E34")
        self.compare("law tie(a,b,c,d,e,f)=(if a<b {max(c,d)}else{min(e,f)})"
                     "==(if b>=a {max(c,d)}else{min(e,f)})", "E34")

    def test_repeated_operands(self):
        prefix = "law same(a,b,c,d,e,f)=(if a<b {c}else{max(d,max(e,f))})=="
        for yes in ("max(c,c)", "min(c,c)", "median(c,c,d)", "median(c,d,c)",
                    "median(d,c,c)", "if d<a {c}else{c}"):
            self.compare(prefix + f"if b>a {{{yes}}}else{{max(max(f,e),d)}}")
        for yes in ("max(c,d)", "min(d,c)", "median(c,d,d)", "median(d,c,d)",
                    "median(d,d,c)", "if d<a {c}else{d}"):
            self.compare(prefix + f"if b>a {{{yes}}}else{{max(max(f,e),d)}}", "E34")
        for op in ("min", "max"):
            expr = f"{op}(c,d)"
            lhs = f"law same(a,b,c,d,e,f)=(if a<b {{{expr}}}else{{max(e,f)}})=="
            for x in ("c", "d", "e"):
                for y in (f"{op}({expr},{x})", f"{op}({x},{expr})"):
                    self.compare(lhs + f"if a<b {{{y}}}else{{max(e,f)}}",
                                 "E34" if x == "e" else None)
            other = "max" if op == "min" else "min"
            self.compare(lhs + f"if a<b {{{other}({expr},c)}}else{{max(e,f)}}", "E34")
        # Reuse the signed Boolean number, including when it is negated.
        lhs = "law same(a,b,c,d,e,f)=(if a>=b {max(c,d)}else{min(e,f)})=="
        for op in ("&&", "||"):
            self.compare(lhs + f"if a>=b {op} !(a<b) {{max(c,d)}}else{{min(e,f)}}")
            self.compare(lhs + f"if a>=b {op} a<b {{max(c,d)}}else{{min(e,f)}}", "E34")
        for op in ("==", "!="):
            self.compare(lhs + f"if (a>=b){op}(a>=b) {{max(c,d)}}else{{min(e,f)}}", "E34")
        # Distinct raw nodes can have the same representative.
        self.compare(lhs + "if b<=a {median(max(d,c),e,max(c,d))}else{min(e,f)}")
        self.compare(lhs + "if b<=a {median(max(d,c),e,min(c,d))}else{min(e,f)}", "E34")

    def test_absorption(self):
        for outer, inner in (("min", "max"), ("max", "min")):
            for x in ("c", "d", "e"):
                lhs = f"law absorb(a,b,c,d,e,f)=(if a<b {{{x}}}else{{max(e,f)}})=="
                pair = f"{inner}(c,d)"
                for expr in (f"{outer}({pair},{x})", f"{outer}({x},{pair})"):
                    self.compare(lhs + f"if a<b {{{expr}}}else{{max(e,f)}}",
                                 "E34" if x == "e" else None)
        lhs = "law absorb(a,b,c,d,e,f)=(if a<b {max(c,d)}else{min(e,f)})=="
        self.compare(lhs + "if a<b {min(max(max(d,c),e),max(c,d))}else{min(e,f)}")
        self.compare(lhs + "if a<b {min(median(c,d,e),max(c,d))}else{min(e,f)}", "E34")

    def test_guard_table_limit(self):
        args = ",".join(x+":int" for x in "abcdef")
        for count, repeated in ((62, False), (63, False), (63, True)):
            # Alternating operands keep all extrema distinct. Repeating
            # the same operand needs only one key per branch.
            left, right = "c", "e"
            for i in range(count):
                if i % 2:
                    x = "d" if repeated or i % 4 == 1 else "a"
                    left = f"max({x},{left})"
                else:
                    x = "f" if repeated or i % 4 == 0 else "b"
                    right = f"min({x},{right})"
            src = (f"law big({args})=(if a<b {{{left}}}else{{{right}}})"
                   f"==(if b>a {{{left}}}else{{{right}}})")
            self.compare(src, incomplete=count == 63 and not repeated)
            self.compare(src.replace("b>a", "b>=a"), "E34")

    def test_threshold_lanes(self):
        # For each assignment, build two functions which disagree only
        # there. At threshold 1 the inputs 0 and 1 realize that assignment.
        def fold(op, terms, empty):
            if not terms:
                return empty
            acc = terms[0]
            for x in terms[1:]:
                acc = f"{op}({acc},{x})"
            return acc

        names = "abcdefgh"
        args = ",".join(x+":int" for x in names)
        for lane in range(256):
            high = [x for i, x in enumerate(names) if lane & (1 << i)]
            low = [x for x in names if x not in high]
            left = fold("min", high, "1")
            right = fold("max", low, "0")
            src = f"law lane({args})={left}==min({left},{right})"
            with self.subTest(lane=lane):
                self.compare(src, "E34")

    def test_fallback(self):
        self.compare("fn main(x)=x\nlaw arith(x)=main(x)+0==x", incomplete=True)
        self.compare("fn main(x)=x\nlaw arith(x)=main(x)*1==x", incomplete=True)
        self.compare("fn main(x)=x+1", "E30")
        self.compare("fn main(x)=1/x", "E31")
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
