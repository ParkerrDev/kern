"""Deferred initialization and checked updates to scalar task bindings."""
from itertools import product
import re
import unittest

from borrows import ROOT, TARGETS, TaskCase, task


FLAGS = ((), ("--opt",))


class Assignment(TaskCase):
    def test_continuing_paths(self):
        arms = ("", "x=7;", "return 0;")
        for left, right in product(arms, repeat=2):
            paths = [arm for arm in (left, right) if arm != "return 0;"]
            if not paths:
                continue
            branch = f"if argc()==1 {{{left}}}"
            if right:
                branch += f" else {{{right}}}"
            for arch, flags, write in product(TARGETS, FLAGS, ("", "x=9;")):
                with self.subTest(branch=branch, write=write, arch=arch, flags=flags):
                    valid = not any(paths) if write else all(paths)
                    source = task("", "let x;" + branch + write + "number(1,x);")
                    self.build(source, arch, None if valid else "E73", flags)
                    if valid:
                        for args, arm in (((), left), (("a",), right)):
                            expected = {"return 0;": b"", "x=7;": b"7", "": b"9"}[arm]
                            self.execute(arch, expected, args)

    def test_nested_and_typed(self):
        source = task("", """
            let a:i64; let b:u64; let c:f32; let d:f64;
            if argc()==1 {
                a=4; b=8u;
            } else {
                b=3u;
                if argc()==2 {a=7;} else {a=9;}
            }
            c=f32(a); d=f64(c);
            number(1,i64(d)); number(1,b);
        """)
        for arch, flags in product(TARGETS, FLAGS):
            self.build(source, arch, flags=flags)
            for args, expected in (((), b"48"), (("a",), b"73"), (("a", "b"), b"93")):
                self.execute(arch, expected, args)
            self.build(source.replace("b=3u", "b=3"), arch, "E12", flags)

    def test_handler_and_borrow(self):
        source = task("buf b[8];", """
            let x;
            borrow var dst=b {
                try let n=arg(1,dst) else {x=5; number(1,x); return 0;}
                x=n;
            }
            number(1,x);
        """)
        for arch, flags in product(TARGETS, FLAGS):
            self.build(source, arch, flags=flags)
            self.execute(arch, b"5")
            self.execute(arch, b"3", ("abc",))
            self.build(source.replace("x=n;", "x=n+x;"), arch, "E73", flags)
            self.build(source.replace("x=5;", ""), arch, "E73", flags)

    def test_loop_scope(self):
        body = """
            let result;
            var i=0;
            while i<3 {
                let x;
                while i<0 {return 1;}
                if i==0 {x=6;} else {x=i;}
                number(1,x);
                i=i+1;
            }
            result=i;
            number(1,result);
        """
        for arch, flags in product(TARGETS, FLAGS):
            self.build(task("", body), arch, flags=flags)
            self.execute(arch, b"6123")
            outer = "let x; var i=0; while i<2 {x=i; number(1,x); i=i+1;}"
            self.build(task("", outer), arch, "E73", flags)
            nested = "while argc()>1 {let x; while argc()>2 {x=1; number(1,x);}}"
            self.build(task("", nested), arch, "E73", flags)

    def test_compound_manual(self):
        manual = (ROOT / "docs/tasks.md").read_text()
        section = manual.split("## Compound assignment\n", 1)[1].split("\n## ", 1)[0]
        source = section.split("```metal\n", 1)[1].split("```", 1)[0]
        for arch, flags in product(TARGETS, FLAGS):
            self.build(source, arch, flags=flags)
            self.execute(arch, b"0\n")
            self.execute(arch, b"-3\n", ("2", "-9", "4"))
            for args in (("9223372036854775807", "1"), ("1", "2x"), ("0"*257,)):
                self.execute(arch, b"", args, status=2)

    def test_compound_scalars(self):
        # Compare against a grouped expression. The call changes the target
        # after its read, and the second visible effect counts evaluations.
        procs = "proc step(){g=91; byte(1,65); return 2;}"
        cases = [
            ("var g;", "g=5; g+=step(); number(1,g);", procs, b"A7"),
            ("var g;", "borrow var x=g {x+=6; x*=3;} number(1,g);", "", b"18"),
            ("", "var x=20; x-=3+4; x*=2+1; x/=10-7; x%=2*5; number(1,x);", "", b"3"),
            ("", "var x=31u; x%=8u; x+=5u; x-=2u; x*=3u; x/=2u; number(1,x);", "", b"15"),
            ("", "var x=f32(3); x*=f32(1)+f32(3); x-=f32(2); number(1,i64(x));", "", b"10"),
            ("", "var x=f64(7); x+=f64(2); x/=f64(3); number(1,i64(x));", "", b"3"),
            ("", "var i=0; var x=0; while i<20 {x+=i; i+=1;} number(1,x);", "", b"190"),
        ]
        for storage, body, procs, expected in cases:
            source = task(storage, body, procs)
            full = re.sub(r"(\w+)([-+*/%])=([^;]+);", r"\1=\1\2(\3);", source)
            for arch, flags in product(TARGETS, FLAGS):
                with self.subTest(body=body, arch=arch, flags=flags):
                    self.build(full, arch, flags=flags)
                    control = self.dest.read_bytes()
                    self.build(source, arch, flags=flags)
                    self.assertTrue(control == self.dest.read_bytes(), body)
                    self.execute(arch, expected)

    def test_compound_faults(self):
        for update in ("9223372036854775807; x+=1", "-9223372036854775808; x-=1",
                       "9223372036854775807; x*=2", "-9223372036854775808; x/=-1",
                       "1; x%=0", "1u; x/=0u", "0u; x-=1u",
                       "18446744073709551615u; x+=1u", "18446744073709551615u; x*=2u"):
            source = task("", f"byte(1,65); var x={update}; number(1,x);")
            for arch, flags in product(TARGETS, FLAGS):
                with self.subTest(update=update, arch=arch, flags=flags):
                    self.build(source, arch, flags=flags)
                    self.execute(arch, b"A", status=2)

    def test_compound_rejections(self):
        for source, error in (
            (task("", "let x; x+=1; number(1,x);"), "E73"),
            (task("", "let x=1; x-=1; number(1,x);"), "E73"),
            (task("", "number(1,f(1));", "proc f(x){x+=1; return x;}"), "E73"),
            (task("", "var x=1; x+=2u; number(1,x);"), "E12"),
            (task("", "var x=true; x+=true;"), "E10"),
            (task("", "var x=f32(2); x%=f32(1);"), "E91"),
            (task("", "var x=1; let y into x=x+1; x+=y;"), "E66"),
            (task("var x;", "borrow r=x {r+=1;}"), "E97"),
            (task("var x;", "borrow r=x {x+=r;}"), "E96"),
            (task("var x;", "borrow r=x {add(); number(1,r);}", "proc add(){x+=1;return 0;}"), "E98"),
            (task("", "var x=1; x+ =2;"), "E02"),
            (task("", "var x=1; x+=;"), "E71"),
            (task("buf b[1];", "b[0]+=1;"), "E02"),
        ):
            for arch, flags in product(TARGETS, FLAGS):
                with self.subTest(source=source, arch=arch, flags=flags):
                    self.build(source, arch, error, flags)

    def test_guards(self):
        for arch, flags in product(TARGETS, FLAGS):
            for body, error in (
                ("let x; x=x+1; number(1,x);", "E73"),
                ("let x; if x==0 {x=1;}", "E73"),
                ("let x; x=1; x=2; number(1,x);", "E73"),
                ("let x=1; x=2; number(1,x);", "E73"),
                ("let x; x=1;", "E16"),
                ("let x; let x=1; number(1,x);", "E15"),
            ):
                with self.subTest(body=body, arch=arch, flags=flags):
                    self.build(task("", body), arch, error, flags)


if __name__ == "__main__":
    unittest.main(verbosity=2)
