"""Static and executable checks for scalar writeback, including indirect effects."""
from itertools import permutations, product
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest

from borrows import ROOT, TARGETS, TaskCase, task

FLAGS = ((), ("--opt",))
START = "let credit into balance=balance+1;"
STORE = "balance=credit;"
READ = "number(1,balance);"
GLOBAL = "var balance;"
WRITERS = """proc change(){ balance=9; return 0; }
             proc outer(){ if argc()>3 { change(); } return balance; }"""


class Writeback(TaskCase):
    def test_client(self):
        example = (ROOT/"examples/writeback.kn").read_text()
        for arch,flags in product(TARGETS,FLAGS):
            self.build(example, arch, flags=flags)
            self.execute(arch, b"016")
            client = (ROOT/"utilities/lfetch.kn").read_text()
            for update,code in (("remaining=residual;","E67"),("hops=following;","E68")):
                self.assertEqual(client.count(update),1)
                self.build(client.replace(update,""), arch, code, ("--net",*flags))

    def test_dynamic_order(self):
        # A pair of outstanding obligations, a loop back edge and short exits.
        src = """task {
          var n;
          proc step(k) {
            var acc=0;
            while acc<4 {
              let into into n=n+1;
              let without into acc=acc+1;
              if k==1 { return n without without,into; }
              n=into;
              if k==2 { return n without without; }
              acc=without;
            }
            return acc;
          }
          proc main() {
            number(1,step(1));
            number(1,step(2));
            number(1,step(3));
            number(1,n);
            return 0;
          }
        }"""
        for arch,flags in product(TARGETS,FLAGS):
            self.build(src, arch, flags=flags)
            self.execute(arch, b"0145")
            for wrong in ("", " without into,without", " without without,without", " without without"):
                self.build(src.replace(" without without,into;",wrong+";"),arch,"E68",flags)

    def test_scalar_types(self):
        src = """task {
          var count:u64;
          var meter:f64;
          proc main() {
            var on=true;
            var f=f32(2);
            let increment into count=wrap_add(count,5u);
            let off into on=!on;
            let scaled into f=f+f;
            let whole into meter=f64(scaled);
            count=increment;
            meter=whole;
            on=off;
            f=scaled;
            if on { return 2; }
            number(1,count);
            number(1,i64(f));
            number(1,i64(meter));
            return 0;
          }
        }"""
        for arch,flags in product(TARGETS,FLAGS):
            self.build(src,arch,flags=flags)
            self.execute(arch,b"544")
            self.build(src.replace("f64(scaled)","scaled"),arch,"E12",flags)

    def test_guards(self):
        bad = [
            ("","E67"), ("number(1,credit);","E67"), ("balance=balance;","E66"),
            ("balance=credit+0;","E66"), ("balance=(credit);","E66"),
            ("balance=credit # comment\n +1;","E66"), ("balance=1;","E66"),
            (STORE+STORE,"E66"), ("if true {"+STORE+"}","E66"),
            ("if true {"+STORE+"} else {"+STORE+"}","E66"),
            ("while false {"+STORE+"}","E66"),
            ("if true {return 0;}"+STORE,"E68"),
            ("if true {return 0 without balance;}"+STORE,"E68"),
            ("let other into balance=credit;"+STORE,"E65"),
            ("credit=balance;"+STORE,"E73"),
        ]
        for arch,flags,local in product(TARGETS,FLAGS,(True,False)):
            for body,code in bad:
                statement = "if true {"+START+body+"}"+READ
                src = task("", "var balance=0;"+statement) if local else task(GLOBAL,statement)
                with self.subTest(arch=arch,local=local,body=body):
                    self.build(src, arch, code, flags)
            for init,code in (("var credit into balance=1;","E71"),
                              ("let credit into balance=1u;","E12"),
                              ("let x=balance; let credit into x=1;","E65")):
                self.build(task(GLOBAL,init+STORE+READ),arch,code,flags)

    def test_return_orders(self):
        # Place an exit at each cut in every ordering of three stores.
        # The independent oracle removes written names from declaration
        # order. It does not count outstanding compiler symbols.
        source = """task {
          var a; var b; var c;
          proc process() {
            let x into a=1;
            let y into b=2;
            let z into c=3;
            BODY
            return 0;
          }
          proc main() {
            process();
            number(1,a); number(1,b); number(1,c);
            return 0;
          }
        }"""
        destinations = dict(zip("xyz","abc",strict=True))
        lists = ["".join(p) for size in range(4) for p in permutations("xyz",size)]
        lists.extend(("xx","yy","zz","xxy"))
        for arch,flags in product(TARGETS,FLAGS):
            accepted = rejected = 0
            for order,cut in product(permutations("xyz"),range(4)):
                pending = "".join(k for k in "zyx" if k not in order[:cut])
                for names in lists:
                    lines = [f"{destinations[k]}={k};" for k in order]
                    clause = " without "+",".join(names) if names else ""
                    lines.insert(cut,"if argc()>1 {return 0"+clause+";}")
                    src = source.replace("BODY"," ".join(lines))
                    if names != pending:
                        # An extra name after a complete list breaks the delimiter.
                        code = "E02" if names.startswith(pending) else "E68"
                        self.build(src,arch,code,flags)
                        rejected += 1
                        continue
                    self.build(src,arch,flags=flags)
                    self.execute(arch,b"123")
                    early = bytes(48 if k in pending else 49+i for i,k in enumerate("xyz"))
                    self.execute(arch,early,["exit"])
                    accepted += 1
            self.assertEqual((accepted,rejected),(24,456))

    def test_effects(self):
        # Exercise shared aliases, direct and transitive writes, and restoration
        # on both sides of a 64-bit effect bitmap word boundary.
        for i,arch in product((0,31,32,63,64),TARGETS):
            decl = "".join(f"var x{j};" for j in range(i))+GLOBAL
            use = "".join(f"number(1,x{j});" for j in range(i))
            read = "borrow view=balance {number(1,view);}"
            write = "borrow var view=balance {view=1;}"
            ok = "if true {"+START+read+STORE+read+"}"+write+"number(1,outer());"
            self.build(task(decl,ok+use,WRITERS),arch)
            self.execute(arch,b"011"+b"0"*i)
            for body,code in (
                (START+write+STORE,"E65"), (START+STORE+write,"E65"),
                (START+read+"outer();"+STORE,"E98"), (START+STORE+"outer();","E98"),
                (START.replace("balance+1","outer()")+STORE,"E98"),
                ("borrow var view=balance {let x into view=1; view=x;}","E65"),
                ("borrow view=balance {"+START+STORE+"}","E65"),
            ):
                self.build(task(decl,body+use+READ,WRITERS),arch,code)
            job = "proc job(idx,count){balance=idx; return count;}"
            self.build(task(decl,START+"number(1,workers(2,job));"+STORE+use,job),
                       arch,"E98",("--workers",))

    def test_model(self):
        lean = Path(shutil.which("lean")).resolve()
        source = (ROOT/"proofs/Writeback.lean").read_text()
        names = ["trace","exactly_once","committed","cancelled"]
        self.assertEqual(re.findall(r"^theorem (\w+)",source,re.M),names)
        audit = "".join(f"#print axioms Writeback.{key}\n" for key in names)
        (self.work/"Writeback.lean").write_text(source+audit)
        opts = dict(cwd=self.work,env=dict(os.environ,LEAN_PATH=str(self.work)),text=True,timeout=60)
        log = subprocess.check_output([lean,"-j1","-t0","-DwarningAsError=true","-o",
                                       "Writeback.olean","Writeback.lean"],**opts)
        for key in names:
            self.assertIn(f"'Writeback.{key}' depends on axioms: [propext]",log.splitlines())
        log = subprocess.check_output([lean.with_name("leanchecker"),"-v","Writeback"],
                                      stderr=subprocess.STDOUT,**opts)
        self.assertIn("replaying Writeback",log)


if __name__ == "__main__":
    unittest.main()
