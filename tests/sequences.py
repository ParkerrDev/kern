"""Exercise the sequence checker independently of the Lean translation."""
import json
import random
import subprocess
import unittest

from induction import Checker, EXAMPLE as ADDITION, ROOT, TARGETS
from session import request, session

MODULE = (ROOT/"examples/sequences.kn").read_text()
HEADER = MODULE.split("  law")[0]
INVALID = MODULE.replace("== xs by xs using", "== nil(A) by xs using")


def literal(values):
    term = "nil(A)"
    for value in reversed(values):
        term = f"cons({value},{term})"
    return term


class Sequences(Checker):
    def test_examples(self):
        for target in TARGETS:
            self.compile(MODULE, target=target)
            self.compile(INVALID, "E56", target=target)
            for flags in (("--io",), ("--io","--opt")):
                program = "task {proc main(){return 0;}}"
                self.compile(MODULE+program, target=target, flags=flags)
                self.compile(INVALID+program, "E56", target=target, flags=flags)
                self.compile(MODULE.replace("== len(xs)", "== 0")+program, "E56", target=target, flags=flags)
                self.compile(MODULE.replace("== join(xs,join(ys,zs))", "== join(ys,zs)")+program,
                             "E56", target=target, flags=flags)
                self.compile(MODULE.replace("== cons(a,rev(xs))", "== rev(xs)")+program, "E55",
                             target=target, flags=flags)
        self.compile(MODULE.replace(" using rev_last(rev(xs),head)", ""), "E56")
        self.compile(MODULE.replace("rev_last(rev(xs),head)", "rev_last(xs,head)"), "E56")
        self.compile(MODULE, "E29", "smt")
        self.compile(MODULE + "fn main(x)=rev(x)", "E22")
        self.compile(MODULE + "law ext(x)=map(x,x)==x", "E22")
        self.compile(MODULE + "nat {law bad(x)=rev(x)==x}", "E17")
        self.compile(ADDITION + MODULE + """seq {
          law size(xs:[A]) = plus(len(xs),0)==len(xs) using right_zero(len(xs))
          law product(xs:[A],a:A) = rev(join(xs,cons(a,nil(A))))==cons(a,rev(xs))
            using rev_last(xs,a)
        }""")
        self.compile("fn seq(head)=head fn nil(cons)=seq(cons) fn main(x)=nil(x)")
        other = self.work/"proofs.kn"
        other.write_text(MODULE)
        self.compile("fn main(x)=x", "E25", "build", ("--laws", other))

    def test_symbols_and_trust(self):
        for target in TARGETS:
            rows = list(map(json.loads, self.compile(MODULE, mode="symbols", target=target).splitlines()))
            self.assertEqual(len(rows), 20)
            for row in rows:
                self.assertTrue(MODULE[row["byte"]:].startswith(row["name"]))
                kind = "bool" if row["kind"]=="law" else {"map":"[B]","a":"A","f":"A>B"}.get(row["name"],"[A]")
                self.assertEqual(row["type"], kind)
            trust = json.loads(self.compile(MODULE, mode="assumptions", target=target))
            self.assertEqual(trust["source"], MODULE)
            self.assertEqual(trust["foreign"], [])
            self.assertEqual(trust["declarations"], [
                dict(kind="law", name=n, direct=[], closure=[])
                for n in ("rev_last","reverse_twice","map_length","append_assoc")])

    def test_type_and_scope(self):
        cases = [
            ("law bad()=nil(A)==nil(B)",57),
            ("law bad(x:A)=x==nil(A)",57),
            ("law bad(x:B)=cons(x,nil(A))==nil(A)",57),
            ("law bad(xs:[A])=cons(xs,nil(A))==xs",57),
            ("law bad(xs:[A])=succ(xs)==0",57),
            ("law bad(xs:[A])=len(xs)==xs",57),
            ("law bad(x:A)=len(x)==0",57),
            ("law bad(x:A,f:B>A)=f(x)==x",57),
            ("law bad(x:A,f:A>B)=f(x)==x",57),
            ("law bad(xs:[A],f:B>A)=map(xs,f)==xs",57),
            ("law bad(xs:[B],f:A>B)=map(xs,f)==xs",57),
            ("law bad(xs:[A])=xs==xs by xs using same(head)",57),
            ("law bad(x:A)=x==x by x",58),
            ("law bad(xs:nat)=xs==xs by xs",58),
            ("rec bad(xs:A)=nil(A)|prev",58),
            ("rec bad(xs:[A])=nil(B)|cons(head,prev)",57),
            ("rec bad(xs:[A])=nil(A)|nil(B)",57),
            ("rec bad(xs:[A])=head|head",17),
            ("rec bad(xs:[A])=nil(A)|bad(xs)",17),
            ("law bad(xs:[A])=xs==xs using same(head)",17),
            ("law bad(xs:[A])=xs==xs by xs using same(prev)",17),
            ("law bad(xs:[A])=xs==head by xs",17),
            ("law bad(xs:[A])=xs==xs by xs using bad(xs)",17),
            ("law bad(xs:[A],a:A)=xs==xs by xs using elem(a)",16),
            ("law bad(head:A)=head==head",15),
            ("law bad(xs:[Alpha])=xs==xs",57),
            ("law bad(xs:[a])=xs==xs",57),
            ("law bad(xs:[A],ys:[A])=xs==ys",54),
            ("law bad(a:A,b:A)=cons(a,nil(A))==cons(b,nil(A))",54),
            ("law bad(x:A,f:A>B,g:A>B)=f(x)==g(x)",54),
            ("law bad(x:A,y:A,f:A>B)=f(x)==f(y)",54),
        ]
        for body, code in cases:
            with self.subTest(body=body):
                self.compile(HEADER+" law same(xs:[A])=xs==xs law elem(x:A)=x==x "+body+"}", f"E{code}")

    def test_general_recursion(self):
        self.compile("""seq {
          rec size(xs:[Z])=0|succ(prev)
          rec copy(xs:[Z])=nil(Z)|cons(head,prev)
          rec tails(xs:[Z])=nil(Z)|xs
          rec images(xs:[Z],f:Z>R)=nil(R)|cons(f(head),prev)
          law count(xs:[Z])=size(xs)==len(xs) by xs
          law tail(x:Z,xs:[Z])=tails(cons(x,xs))==xs
          law copy_eq(xs:[Z])=copy(xs)==xs by xs
          law length(xs:[Z],f:Z>R)=len(images(xs,f))==len(xs) by xs
          law prefix(f:Z>R,x:Z)=images(cons(x,nil(Z)),f)==cons(f(x),nil(R))
        }""")
        # A proof with the last possible parameter as the induction axis.
        names = list("abcdefghijklmnop")
        params = ",".join(t+":[A]" for t in names)
        rhs = names[0]
        for t in names[1:]:
            rhs = f"join({t},{rhs})"
        self.compile(HEADER+f"law many({params})={rhs}=={rhs} by p"+"}")
        self.compile(HEADER+"law huge(a:A)=len("+literal(["a"]*260)+")==0}","E53")

    def test_step_only_hint_limit(self):
        # Only the last of 32 instances supplies the required head lemma.
        # The empty case has no head, even at the highest mask bit.
        needle = "using rev_last(rev(xs),head)"
        prefix = "law same(xs:[A])=xs==xs "
        source = MODULE.replace("law reverse_twice",prefix+"law reverse_twice")
        for n, code in ((31, None), (32, "E53")):
            hints = ["same(xs)"] * n + ["rev_last(rev(xs),head)"]
            self.compile(source.replace(needle, "using " + ",".join(hints)), code)
        self.compile(source.replace(needle, "using " + ",".join(["same(xs)"] * 32)), "E56")

    def test_definitions_and_mixed_sorts(self):
        source = ADDITION + HEADER + """
          def once(x:A,f:A>B)=cons(f(x),nil(B))
          def offset(xs:[A],n:nat)=plus(len(xs),n)
          law one(x:A,f:A>B)=map(cons(x,nil(A)),f)==once(x,f)
          law zero(xs:[A])=offset(xs,0)==len(xs) using right_zero(len(xs))
        }"""
        self.compile(source)
        self.compile(source.replace("==once(x,f)", "==cons(x,nil(A))"), "E57")
        self.compile(source.replace("offset(xs,0)", "offset(xs,xs)"), "E57")
        self.compile(source.replace("==len(xs)", "==succ(len(xs))"), "E54")

    def test_concrete_folds(self):
        rng = random.Random(418993)
        for _ in range(40):
            x, y = ([rng.choice("abc") for _ in range(rng.randrange(1,11))] for _ in range(2))
            args = ",".join(c+":A" for c in sorted(set(x+y)))
            left = f"rev(join({literal(x)},{literal(y)}))"
            right = literal((x+y)[::-1])
            start = HEADER+f"law value({args})={left}=="
            self.compile(start+right+"}")
            self.compile(start+literal((x+y)[::-1][1:])+"}", "E54")

    def test_erasure_and_session(self):
        for target in TARGETS:
            for program, flags, args, expected in (
                ("fn main(x)=x", (), ["37"], b"37\n"),
                ("task {proc main(){number(1,37);return 0;}}", ("--io","--opt"), [], b"37")
            ):
                self.compile(program, mode="build", flags=flags, target=target)
                image = self.out.read_bytes()
                self.compile(MODULE+program, mode="build", flags=flags, target=target)
                self.assertEqual(self.out.read_bytes(), image)
                self.assertEqual(subprocess.check_output([*target[2], self.out, *args], timeout=5), expected)
                self.compile(INVALID+program, "E56", "build", flags, target)
                self.assertEqual(self.out.read_bytes(), image)
        with session(ROOT/"kern-cross", self.work) as process:
            for code, source in [(None, MODULE), ("E56", INVALID), (None, ADDITION),
                                 ("E17", "seq {rec f(xs:[A])=nil(A)|cons(head,missing)}"),
                                 ("E17", "seq {law bad(xs:[A])=xs==head}"),
                                 ("E17", "seq {law bad(xs:[A])=xs==prev}"), (None, MODULE)]:
                self.src.write_text(source)
                result = request(process, "check", "test.kn", "--no-solver", error=code)
                self.assertEqual(result, "rejected" if code else "none")


if __name__ == "__main__":
    unittest.main()
