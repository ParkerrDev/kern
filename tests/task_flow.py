"""Check task exits at block boundaries and execute both sides of each branch."""
from itertools import product
import json
import subprocess
import unittest

from borrows import ROOT, TARGETS, TaskCase


BRANCHES = """task {
  buf data[1];
  proc choose(x){
    if x==0 { return 3; }
    else { if x==1 { return 5; } else { return 7; } }
  }
  proc mixed(x){
    var y=0;
    if x==0 { return 11; } else { y=x; }
    if y==1 { y=13; } else { return 17; }
    return y;
  }
  proc main(){
    borrow var row=data {
      row[0]=choose(0);
      if row[0]!=3 || choose(1)!=5 || choose(2)!=7 { return 1; }
      if mixed(0)!=11 || mixed(1)!=13 { return 2; } else { return mixed(2); }
    }
  }
}"""


class TaskFlow(TaskCase):
    def assert_exit(self, arch, status, args=(), stderr=b""):
        prefix = ["qemu-aarch64-static"] if arch == "aarch64" else []
        result = subprocess.run([*prefix, self.dest, *args], capture_output=True, timeout=10)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (status, b"", stderr))

    def test_integer_lines(self):
        source = """task {
          var calls;
          proc step(){calls+=1; return calls;}
          proc main(){
            say(-9223372036854775808);
            say(18446744073709551615u);
            while calls<3 {say(step());}
            warn(calls+1);
            warn(18446744073709551615u);
            if argc()>1 {fail(-7);} else {fail(8u);}
          }
        }"""
        control = source
        for name, fd, expr in (("say", 1, "-9223372036854775808"),
                               ("say", 1, "18446744073709551615u"),
                               ("say", 1, "step()"), ("warn", 2, "calls+1"),
                               ("warn", 2, "18446744073709551615u")):
            control = control.replace(f"{name}({expr});", f"number({fd},{expr}); byte({fd},10);")
        stdout = b"-9223372036854775808\n18446744073709551615\n1\n2\n3\n"
        stderr = b"4\n18446744073709551615\n"
        for arch, flags in product(TARGETS, ((), ("--opt",))):
            with self.subTest(arch=arch, flags=flags):
                self.build(control, arch, flags=flags)
                image = self.dest.read_bytes()
                self.build(source, arch, flags=flags)
                self.assertTrue(image == self.dest.read_bytes())
                prefix = ["qemu-aarch64-static"] if arch == "aarch64" else []
                for args, last in (([], b"8\n"), (["x"], b"-7\n")):
                    run = subprocess.run([*prefix, self.dest, *args], capture_output=True, timeout=10)
                    self.assertEqual((run.returncode, run.stdout, run.stderr), (2, stdout, stderr + last))

    def test_integer_line_errors(self):
        for arch, flags in product(TARGETS, ((), ("--opt",))):
            for body, code in (("say(true);", "E10"), ("warn(f32(1));", "E10"),
                               ("fail(f64(1));", "E10"), ("say(1,2);", "E02"),
                               ("let x; say(x);", "E73"), ("fail(1);", "E77")):
                with self.subTest(arch=arch, flags=flags, body=body):
                    self.build("task {proc main(){" + body + "return 0;}}", arch, code, flags)
            for stmt in ("say", "warn", "fail"):
                body = stmt + "(9223372036854775807+1);"
                if stmt != "fail":
                    body += "return 0;"
                self.build("task {proc main(){byte(1,65);" + body + "}}", arch, flags=flags)
                self.execute(arch, b"A", status=2)

    def test_prefix_slices(self):
        source = """task {
          buf a[8]; buf b[8];
          proc mark(x){number(1,x); return x;}
          proc main(){
            let prefix=put(a,0,"abcabd");
            b[0]=120;
            borrow row=a {
              say(cmpbytes.prefix(row,mark(3),mark(3)));
              say(sadbytes.prefix(row,mark(3),mark(3)));
              say(findbytes.prefix(row,mark(1),mark(5),mark(2)));
              say(findbytes.prefix(row,1,prefix-1,3));
              say(cmpbytes.prefix(row,sadbytes.prefix(b,0,1),prefix));
              say(findbytes.prefix(row,findbytes.prefix(b,1,6,1),1,0));
              say(cmpbytes.prefix(row,8,0));
              say(sadbytes.prefix(row,8,0));
            }
            return 0;
          }
        }"""
        control = source
        for short, full in (
            ("cmpbytes.prefix(row,mark(3),", "cmpbytes(row,mark(3),row,0,"),
            ("sadbytes.prefix(row,mark(3),", "sadbytes(row,mark(3),row,0,"),
            ("findbytes.prefix(row,mark(1),mark(5),", "findbytes(row,mark(1),mark(5),row,0,"),
            ("findbytes.prefix(row,1,prefix-1,", "findbytes(row,1,prefix-1,row,0,"),
            ("cmpbytes.prefix(row,sadbytes.prefix(b,0,1),", "cmpbytes(row,sadbytes(b,0,b,0,1),row,0,"),
            ("findbytes.prefix(row,findbytes.prefix(b,1,6,1),1,", "findbytes(row,findbytes(b,1,6,b,0,1),1,row,0,"),
            ("cmpbytes.prefix(row,8,", "cmpbytes(row,8,row,0,"),
            ("sadbytes.prefix(row,8,", "sadbytes(row,8,row,0,"),
        ):
            control = control.replace(short, full)
        self.assertNotIn(".prefix", control)
        for arch, flags in product(TARGETS, ((), ("--opt",))):
            with self.subTest(arch=arch, flags=flags):
                self.build(control, arch, flags=flags)
                image = self.dest.read_bytes()
                self.build(source, arch, flags=flags)
                self.assertTrue(image == self.dest.read_bytes())
                self.execute(arch, b"331\n331\n1523\n6\n0\n7\n0\n0\n")

    def test_prefix_failures(self):
        def task(body):
            return "task {buf b[8];proc main(){" + body + "return 0;}}"

        for arch, flags in product(TARGETS, ((), ("--opt",))):
            for expr in ("cmpbytes.prefix(b,9,0)", "cmpbytes.prefix(b,1,8)",
                         "sadbytes.prefix(b,0,-1)", "sadbytes.prefix(b,1,9223372036854775807)",
                         "findbytes.prefix(b,-1,0,0)", "findbytes.prefix(b,8,0,9)",
                         "findbytes.prefix(b,2,7,0)", "findbytes.prefix(b,1,0,-1)"):
                with self.subTest(arch=arch, expr=expr, flags=flags):
                    self.build(task(f"say({expr});"), arch, flags=flags)
                    self.execute(arch, b"", status=2)
            for body, code in (
                ("borrow var x=b {say(cmpbytes.prefix(b,0,1)+x[0]);}", "E96"),
                ("say(sadbytes.prefix(b,false,1));", "E10"),
                ("say(findbytes.prefix(b,1,0,1u));", "E10"),
                ("say(cmpbytes.prefix(b,0,0,1));", "E02"),
                ("say(findbytes.prefix(b,0,1));", "E02"),
                ("say(findbytes.prefixes(b,0,1,1));", "E71"),
                ("say(countbyte.prefix(b,0,1,0));", "E71"),
            ):
                with self.subTest(arch=arch, body=body, flags=flags):
                    self.build(task(body), arch, code, flags)

    def test_decimal_argument(self):
        source = """task {
          buf b[20];
          proc index(){byte(1,35); return 1;}
          proc main(){
            borrow var dst=b {
              say(arg.i64(dst,index()));
              byte(1,dst[0]);
            }
            return 0;
          }
        }"""
        control = source.replace("arg.i64(dst,index())", "parse64(dst,0,arg(index(),dst))")
        for arch, flags in product(TARGETS, ((), ("--opt",))):
            with self.subTest(arch=arch, flags=flags):
                self.build(control, arch, flags=flags)
                image = self.dest.read_bytes()
                self.build(source, arch, flags=flags)
                self.assertTrue(image == self.dest.read_bytes())
                for arg in ("-9223372036854775808", "9223372036854775807", "-0", "00017"):
                    self.execute(arch, f"#{int(arg)}\n{arg[0]}".encode(), [arg])
                for args in ([], [""], ["+2"], [" 1"], ["2x"], ["-9223372036854775809"],
                             ["9223372036854775808"], ["0"*20], ["0"*21]):
                    self.execute(arch, b"#", args, status=2)
                nested = "task {buf b[8]; proc main(){say(arg.i64(b,arg.i64(b,1))); return 0;}}"
                self.build(nested, arch, flags=flags)
                self.execute(arch, b"-31\n", ["2", "-31"])
                self.execute(arch, b"4\n", ["0002", "4"])

    def test_decimal_argument_access(self):
        for arch in TARGETS:
            for body, code in (("borrow r=b {say(arg.i64(r,1));}", "E97"),
                               ("borrow r=b {say(arg.i64(b,1)+r[0]);}", "E96"),
                               ("borrow r=b {say(readarg()+r[0]);}", "E98"),
                               ("say(arg.i64(b,1u));", "E10"),
                               ("say(arg.i64(b,false));", "E10"),
                               ("say(arg.i64(b,1,2));", "E02"),
                               ("try let x=arg.i64(b,1) else {return 2;} say(x);", "E78")):
                proc = "proc readarg(){return arg.i64(b,1);}" if "readarg()" in body else ""
                source = "task {buf b[20];" + proc + "proc main(){" + body + "return 0;}}"
                with self.subTest(arch=arch, body=body):
                    self.build(source, arch, code)
            self.build("task {words w[1]; proc main(){return arg.i64(w,1);}}", arch, "E74")

    def test_join_and_borrow(self):
        for arch in TARGETS:
            for flags in ((), ("--opt",)):
                with self.subTest(arch=arch, flags=flags):
                    self.build(BRANCHES, arch, flags=flags)
                    self.assert_exit(arch, 17)

    def test_four_paths(self):
        leaves = {"": (9, b""), "return 7;": (7, b""), 'fail("stop");': (2, b"stop\n")}
        for paths in product(leaves, repeat=4):
            a, b, c, d = paths
            tree = ("task {proc main(){ if argc()<3 {"
                    f"if argc()==1 {{{a}}} else {{{b}}}"
                    "} else {"
                    f"if argc()==3 {{{c}}} else {{{d}}}"
                    "}")
            for arch in TARGETS:
                with self.subTest(arch=arch, paths=paths):
                    valid, invalid = tree + "}}", tree + "return 9;}}"
                    if not all(paths):
                        valid, invalid = invalid, valid
                    self.build(invalid, arch, "E77" if all(paths) else "E72")
                    self.build(valid, arch, flags=("--opt",))
                    for i, path in enumerate(paths):
                        status, stderr = leaves[path]
                        self.assert_exit(arch, status, ["x"]*i, stderr)

    def test_handler_and_writeback(self):
        source = """task {buf b[8]; var x; proc main(){
          let y into x=x+1;
          try let n=arg(1,b) else {
            if errno()==22 {return 1 without y;} else {fail("bad");}
          }
          x=y;
          return n+x;
        }}"""
        for arch in TARGETS:
            with self.subTest(arch=arch):
                self.build(source, arch)
                self.assert_exit(arch, 1)
                self.assert_exit(arch, 4, ["abc"])
                self.assert_exit(arch, 2, ["oversized"], b"bad\n")
                self.build(source.replace(" without y", ""), arch, "E68")
                self.build(source.replace("fail(", "warn("), arch, "E78")

    def test_dead_write_does_not_complete_update(self):
        source = """task {var x; proc main(){
          let y into x=x+1;
          if argc()>1 {return 1 without y;} else {return 0 without y;}
        """
        for arch in TARGETS:
            self.build(source + "}}", arch, "E67")
            self.build(source + "x=y;}}", arch, "E77")

    def test_first_unreachable_statement(self):
        for arch in TARGETS:
            for storage, exit_path in (
                    ("", 'fail("stop");'),
                    ("", "if argc()>1 {return 1;} else {return 0;}"),
                    ("buf b[1];", 'borrow r=b {if r[0]==0 {return 1;} else {fail("stop");}}')):
                with self.subTest(arch=arch, body=exit_path):
                    source = f"task {{ {storage} proc main(){{\n{exit_path}\nreturn 2;\n}}}}"
                    self.build(source, arch, "E77")
                    cmd = [ROOT/"kern-cross", "--json", "check", self.src, "--target", arch, "--io"]
                    result = subprocess.run(cmd, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, 1)
                    detail = json.loads(result.stderr)
                    self.assertEqual((detail["code"], detail["line"]), ("E77", 3))

    def test_fallthrough(self):
        for arch in TARGETS:
            for body in ("if argc()>1 {return 0;}", "while argc()>1 {return 0;}",
                         'if argc()>1 {fail("stop");} else {warn("ok");}',
                         'if argc()>1 {warn("ok");} else {return 0;}',
                         'try close(-1) else {fail("stop");}'):
                with self.subTest(arch=arch, body=body):
                    self.build("task {proc main(){" + body + "}}", arch, "E72")


if __name__ == "__main__":
    unittest.main(verbosity=2)
