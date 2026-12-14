"""First writes to immutable task locals across control flow."""
from itertools import product
import unittest

from borrows import TARGETS, TaskCase, task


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
