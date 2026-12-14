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
