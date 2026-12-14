"""Check the new structural rules against concrete oracles and false equations."""
import itertools
import json
import subprocess
import unittest

from induction import Checker, ROOT, TARGETS
from session import request, session

MODULE = (ROOT/"examples/sets.kn").read_text()
HEADER = MODULE.split("  law")[0]
INVALID = MODULE.replace("head || peer", "head && peer")


def literal(bits):
    term = "nil(bool)"
    for bit in reversed(bits):
        term = f"cons({str(bit).lower()},{term})"
    return term


class Sets(Checker):
    def test_mutants(self):
        for target in TARGETS:
            self.compile(MODULE, target=target)
            for before, after, code in [
                ("== xs by", "== nil(bool) by", 56),
                ("== member(xs,i) || member(ys,i)", "== member(xs,i)", 55),
                ("== member(xs,i) || member(ys,i)", "== member(ys,i)", 56),
                ("= ys |", "= nil(bool) |", 55),
                ("cons(head,xs)", "xs", 56),
                ("head || peer", "peer", 56),
                ("head || peer", "head", 56),
                ("false | head", "false | !head", 56),
                ("head | prev", "head | !prev", 56),
                ("by xs,ys,i", "by xs,ys", 56),
                ("by xs,ys,i", "by xs,i", 56),
                ("by xs,ys,i", "cases xs,ys,i", 54),
            ]:
                with self.subTest(edit=after):
                    self.compile(MODULE.replace(before,after),f"E{code}",target=target)

    def test_branch_types_and_scope(self):
        for body, code in [
            ("zip f(xs:[A])=xs|xs|prev", 23),
            ("zip f(xs:[A],y:bool)=xs|xs|prev",57),
            ("zip f(xs:[A],ys:[A])=xs|prev|prev",17),
            ("zip f(xs:[A],ys:[A])=xs|cons(peer,xs)|prev",17),
            ("zip f(xs:[A],ys:[A])=cons(head,xs)|xs|prev",17),
            ("zip f(xs:[A],ys:[B])=xs|xs|cons(peer,prev)",57),
            ("zip f(xs:[A],i:nat)=xs|xs|cons(peer,prev)",17),
            ("zip f(xs:[A],ys:[A])=xs|0|xs",57),
            ("zip f(xs:[A],peer:[A])=peer|xs|xs",15),
            ("law p(xs:[A])=xs==xs by xs,xs",58),
            ("law p(a:bool)=a==a cases a,a",58),
            ("law p(a:bool)=a==a cases b",17),
            ("law p(a:A)=a==a cases a",57),
            ("law p(a:A)=a||a==a",57),
            ("law p(a:bool)=a&&0==false",57),
            ("law p(a:A)=!a==a",57),
            ("law p(a:bool)=cons(a,nil(A))==nil(A)",57),
            ("law p(a:bool)=a==head",17),
            ("law p(a:bool)=a==peer",17),
            ("law p(a:bool)=a==prev",17),
            ("law p(a:bool)=a==a cases",3),
        ]:
            with self.subTest(body=body):
                self.compile(HEADER+body+"}",f"E{code:02d}")

    def test_concrete_unequal_lengths(self):
        vectors = [v for n in range(4) for v in itertools.product((False,True),repeat=n)]
        for a in vectors:
            laws = []
            for b in vectors:
                union = [x or y for x,y in itertools.zip_longest(a,b,fillvalue=False)]
                call = f"union({literal(a)},{literal(b)})"
                laws.append(f"{call}=={literal(union)}")
                for i in range(5):
                    result = i<len(union) and union[i]
                    laws.append(f"member({call},{i})=={str(result).lower()}")
            self.compile(HEADER+" ".join(f"law p{i}()={text}" for i,text in enumerate(laws))+"}")
            self.compile(HEADER+f"law wrong()=member({literal(a)},{len(a)})==true}}","E54")

    def test_independent_slots(self):
        # Each selected triple has a unique failing branch. This detects
        # skipping even one corner or sharing the value of two splits.
        for bits in itertools.product((False,True),repeat=3):
            just_one = " && ".join(("" if on else "!")+n for n,on in zip("abc",bits))
            self.compile(f"seq {{law p(a:bool,b:bool,c:bool)={just_one}==false cases a,b,c}}","E54")
        self.compile(HEADER+"""law distinct(a:[bool],b:[bool],c:[bool])=
          member(union(a,b),0) == member(c,0) by a,b,c }""","E55")
        self.compile(HEADER+"""law distinct(a:[bool],b:[bool])=
          member(a,0) == member(b,0) cases a,b }""","E54")
        # Empty and unequal-length cases always agree. Only the two
        # independent symbolic heads in the paired case can refute it.
        self.compile("""seq {
          zip same(a:[bool],b:[bool])=true|true|(!head||peer)
          law p(a:[bool],b:[bool])=same(a,b)==true cases a,b
        }""","E54")
        params = ",".join(x+":bool" for x in "abcdefghijklmnop")
        self.compile("seq {law full("+params+")="+"&&".join("abcdefghijklmnop")+
                     "==false cases "+",".join("abcdefghijklmnop")+"}", "E53")
        self.compile("seq {law long()="+"!"*300+"true==true}","E53")

    def test_general_zip_and_boolean_functions(self):
        body = """seq {
          zip take(xs:[A],n:nat)=nil(A)|nil(A)|cons(head,prev)
          zip drop(xs:[A],n:nat)=nil(A)|cons(head,xs)|prev
          rec join(xs:[A],ys:[A])=ys|cons(head,prev)
          law restore(n:nat,xs:[A])=join(take(xs,n),drop(xs,n))==xs by xs,n
          zip blend(xs:[A],ys:[B],f:B>bool)=nil(bool)|nil(bool)|cons(f(peer),prev)
          law first(xs:[A],a:A,b:B,f:B>bool)=blend(cons(a,xs),cons(b,nil(B)),f)==cons(f(b),nil(bool)) cases xs
          def flip(f:bool>bool,x:bool)=!f(x)
          law complement(p:bool,q:bool)=!(p||q)==!p&&!q cases p,q
          law simplify(p:bool)=!!p||p&&false==p
          law bound(p:bool)=p&&!p==false cases p
          law third(peer:bool)=peer==peer
        }"""
        self.compile(body)
        rows = list(map(json.loads,self.compile(body,mode="symbols").splitlines()))
        self.assertIn("bool>bool",{r["type"] for r in rows})
        self.assertIn("B>bool",{r["type"] for r in rows})
        self.assertIn("[bool]",{r["type"] for r in rows})
        trust = json.loads(self.compile(MODULE,mode="assumptions"))
        self.assertEqual(trust["declarations"],[dict(name=n,kind="law",direct=[],closure=[])
                                                 for n in ("idempotent","membership")])
        self.compile(MODULE+"fn main(x)=member(x,0)", "E22")

    def test_isolation_and_erasure(self):
        program = "task {proc main(){number(1,72);return 0;}}"
        for target in TARGETS:
            for flags in (("--io",),("--io","--opt")):
                self.compile(program,mode="build",flags=flags,target=target)
                raw = self.out.read_bytes()
                self.compile(MODULE+program,mode="build",flags=flags,target=target)
                self.assertEqual(raw,self.out.read_bytes())
                self.assertEqual(subprocess.check_output([*target[2],self.out],timeout=5),b"72")
                self.compile(INVALID+program,"E56","build",flags,target)
                self.assertEqual(raw,self.out.read_bytes())
        with session(ROOT/"kern-cross", self.work) as process:
            for code,source in [(None,MODULE),("E56",INVALID),("E17",HEADER+"law p()=peer==true}"),
                                ("E54","seq {law f(a:bool)=a==true cases a}"),(None,MODULE)]:
                self.src.write_text(source)
                result = request(process,"check","test.kn","--no-solver",error=code)
                self.assertEqual(result,"rejected" if code else "none")


if __name__ == "__main__":
    unittest.main()
