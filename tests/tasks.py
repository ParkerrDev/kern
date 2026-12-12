"""Exercise language and runtime checks on actual task executables."""
from pathlib import Path
import subprocess
import tempfile
import unittest


def run(command, status=0):
    proc = subprocess.run(command, capture_output=True, timeout=10)
    if proc.returncode != status:
        raise AssertionError((command, proc, status))
    return proc


class Tasks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="build")
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "program.kn"
        self.program = self.src.with_suffix(".elf")

    def compile(self, source, target, flags, expected=0):
        self.src.write_text(source)
        return run(["./kern-cross", "build", self.src, "--target", target, *flags, "-o",
                    self.program], expected)

    def test_rejected(self):
        valid = 'task {proc main(){return 0;}}'
        net = 'task net {buf b[4]; proc main(){'
        tail = ' else { return errno(); } return 0;}}'
        both = ["--io", "--net"]
        self.program.write_bytes(b"previous")
        for src, flags, code in [
                (valid, [], "E70"), (valid, ["--io", "--raw"], "E70"),
                (valid, both, "E79"),
                (net+"return len(b);}}", ["--net"], "E70"),
                (net+"return len(b);}}", ["--io"], "E79"),
                (net+"return len(b);}}", [*both, "--raw"], "E70"),
                (net+"try net(3,b,4,0)"+tail, both, "E78"),
                (net+"try let x=net(4,b,4,0)"+tail, both, "E78"),
                (net+"try net(10,b,4,0)"+tail, both, "E78"),
                (net+"try net(11,b,4,0)"+tail, both, "E79"),
                (net+"try net(argc(),b,4,0)"+tail, both, "E79"),
                (net+"return net(3,b,4,0);}}", both, "E71"),
                (net+"try net(4,b,4,0) else { warn(\"failed\"); } return 0;}}", both, "E78"),
                (net.replace(" net", "")+"try net(4,b,4,0)"+tail, ["--io"], "E79"),
                (valid, ["--io", "--laws", "examples/laws.kn"], "E70"),
                (valid, ["--io", "--strict", "--laws", "examples/laws.kn"], "E70"),
                ("fn main()=0", ["--io"], "E70"),
                ("task {buf a[0]; proc main(){return len(a);}}", ["--io"], "E75"),
                ("task {words a[67108864]; proc main(){return len(a);}}", ["--io"], "E75"),
                ("task {proc main(){return main();}}", ["--io"], "E17"),
                ("task {proc main(){let x=0; x=1; return x;}}", ["--io"], "E73"),
                ("task {proc main(){var x=1; return 0;}}", ["--io"], "E16"),
                ("task {proc main(){var x=1; var x=2; return x;}}", ["--io"], "E15"),
                ("task {proc main(){if 1 {return 1;} return 0;}}", ["--io"], "E12"),
                ("task {proc main(){return true;}}", ["--io"], "E10"),
                ("task {proc main(){return 0; return 1;}}", ["--io"], "E77"),
                ("task {proc main(){}}", ["--io"], "E72"),
                ("task {proc main(x){return x;}}", ["--io"], "E76"),
                ("task {proc main(){return asm(0) \"nop\";}}", ["--io"], "E71"),
                ("task {words a[2];proc main(){return read(0,a,0,1);}}", ["--io"], "E74"),
                ("task {buf a[4];proc main(){read(0,a,0,1);return 0;}}", ["--io"], "E71")]:
            for target in ("x86_64", "aarch64"):
                with self.subTest(target=target, src=src, flags=flags):
                    result = self.compile(src, target, flags, 1)
                    self.assertIn(code.encode(), result.stderr)
                    self.assertEqual(self.program.read_bytes(), b"previous")

    def execute(self, source, status, output):
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            with self.subTest(arch=arch, source=source):
                self.compile(source, arch, ["--io", "--no-solver"])
                run(["./kern", "audit", self.program])
                result = run([*runner, self.program], status)
                self.assertEqual(result.stdout, output)
                self.assertEqual(bool(result.stderr), status == 2)
                image = bytearray(self.program.read_bytes())
                image[180] ^= 1
                self.program.write_bytes(image)
                self.assertEqual(run([*runner, self.program], 65).stdout, b"")

    def test_failures_stop_execution(self):
        self.execute('task {buf a[2]; proc main(){return put(a,1,"ab");}}', 2, b"")
        self.execute('task {buf a[2]; proc main(){return put(a,-1,"a");}}', 2, b"")
        self.execute('task {buf a[2]; proc main(){let n=put(a,0,"ab"); write(1,a,0,n); return 0;}}', 0, b"ab")
        for body in ["b[-1]=1;", "b[4]=0;", "b[0]=256;", "b[1]=-1;", "w[4]=1;",
                     "number(1,b[4]);", "number(1,w[-1]);", "write(1,b,3,2);",
                     "number(1,9223372036854775807+1);", "number(1,-9223372036854775808-1);",
                     "number(1,9223372036854775807*2);", "number(1,-(-9223372036854775808));",
                     "number(1,7/0);", "number(1,-9223372036854775808%-1);", "number(1,arg(999,b));", "bad();", "close(-1);", "byte(1,256);"]:
            source = ("task {buf b[4]; words w[4]; proc bad(){return 1;} proc main(){"
                      "if false {bad();} w[0]=b[0]; if w[0]!=0 {return 3;} " + body + 'say("escaped"); return 0;}}')
            self.execute(source, 2, b"")

    def test_compute_and_short_circuit(self):
        self.execute("""task {
            buf b[2]; words w[2]; var state;
            proc sum(a,c){return a+c;}
            proc main(){
              let ok=true; var v=false;
              if !ok || (v && b[9]==0) {return 2;}
              b[1]=255; w[0]=-9223372036854775808;
              while state<2 {number(1,sum(state,b[state])); byte(1,10); state=state+1;}
              number(1,w[0]); byte(1,10); number(1,-(7*6)); byte(1,10);
              return 0;
            }}""", 0, b"0\n256\n-9223372036854775808\n-42\n")

    def test_checked_task_helpers(self):
        src = """fn spend(left,n) ens out==-1 || (out>=0 && out+n==left) =
          if n<0 || n>left { -1 } else { left-n }
        fn positive(x):bool = x>0
        never over(left,n) = spend(left,n)>=0 && n>left
        task {
          buf b[8];
          proc main() {
            let n=read(0,b,0,len(b));
            if positive(n) {
              number(1,spend(7,n));
              write(1,b,0,n);
            }
            return 0;
          }
        }"""
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            self.compile(src, arch, ["--io"])
            clean = self.program.read_bytes()
            for data, expected in [(b"", b""), (b"a", b"6a"), (b"code", b"3code"),
                                   (b"abcdefgh", b"-1abcdefgh")]:
                p = subprocess.run([*runner, self.program], input=data, timeout=5, capture_output=True)
                self.assertEqual((p.returncode, p.stdout, p.stderr), (0, expected, b""))
            errors = [
                (src.replace("left-n", "left+n"), [], "E30"),
                (src.replace("n>left\n", "n<=left\n"), [], "E35"),
                (src, ["--no-solver"], "E47"),
                (src.replace("left,n) ens", "left,n) req n>0 ens"), [], "E80"),
                (src.replace("positive(x)", "positive(x:u8)"), [], "E80"),
                (src.replace("positive(x):bool = x>0", "positive(x:bool):bool = x"), [], "E80"),
                (src.replace("positive(n)", "positive(true)"), [], "E10"),
                (src.replace("if positive(n)", "positive(n); if true"), [], "E10"),
                ("fn main()=0\n"+src, [], "E80"),
                ("def hidden(x)=x\ntask {proc main(){return hidden(0);}}", [], "E17"),
                ("fn spare(x)=x\ntask {proc main(){return 0;}}", [], "E16"),
                (src.replace("return 0;", "return positive(n);"), [], "E10"),
            ]
            for text, flags, code in errors:
                with self.subTest(arch=arch, code=code, source=text):
                    failure = self.compile(text, arch, ["--io", *flags], 1)
                    self.assertIn(code.encode(), failure.stderr)
                    self.assertEqual(clean, self.program.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
