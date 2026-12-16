"""Black-box checks for the freestanding x86-64 Metal formatter."""
from itertools import product
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FMT = ROOT / "build/metallangfmt"
MAX_SOURCE = 8 << 20

# An independent lexer for comparing all token boundaries, including
# comments. Discard only layout bytes and horizontal comment tails.
LEX = re.compile(
    rb"(?P<space>[\x01-\x20]+)|(?P<comment>(?:#|//)[^\n]*)"
    rb'|(?P<string>"[^"\x00-\x1f]*")|(?P<name>[A-Za-z_][A-Za-z_0-9]*)'
    rb"|(?P<number>[0-9]+u?)|(?P<operator>==|!=|<=|>=|[-+*/%]=|&&|\|\|)|(?P<other>[!-~])"
)


def tokens(data):
    pos = 0
    while pos < len(data):
        match = LEX.match(data, pos)
        if not match:
            raise AssertionError(f"unexpected byte at {pos}")
        pos = match.end()
        kind = match.lastgroup
        if kind != "space":
            text = match.group()
            yield kind, text.rstrip(b" \r\t") if kind == "comment" else text


def command(*args, status=0, stdout=subprocess.PIPE):
    result = subprocess.run(args, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=stdout,
                            stderr=subprocess.PIPE, timeout=20)
    if result.returncode != status:
        raise AssertionError(f"{args!r}: expected {status}, got {result.returncode}, {result.stderr[:512]!r}")
    return result


class Formatter(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.src = self.folder / "input.kn"
        self.canonical = self.folder / "formatted.kn"

    def formatted(self, data):
        self.src.write_bytes(data)
        first = command(FMT, self.src)
        self.assertEqual(first.stderr, b"")
        self.assertEqual(self.src.read_bytes(), data)
        answer = first.stdout
        self.assertEqual(list(tokens(data)), list(tokens(answer)))
        self.assertTrue(answer == b"" or answer.endswith(b"\n"))
        check = command(FMT, "--check", self.src, status=int(data != answer))
        self.assertEqual((check.stdout, check.stderr), (b"", b""))
        self.assertEqual(self.src.read_bytes(), data)
        self.canonical.write_bytes(answer)
        self.assertEqual(command(FMT, self.canonical).stdout, answer)
        self.assertEqual(command(FMT, "--check", self.canonical).stdout, b"")
        return answer

    def test_float_annotations_and_conversions(self):
        source = (b"task{buf b[8];words f:f64[2];proc sq(x:f32):f32{return x*x;}"
                  b"proc main(){f[0]=f64(-sq(f32(3)));let n=putnum(b,0,i64(f[0]));"
                  b"write(1,b,0,n);return 0;}}")
        answer = self.formatted(source)
        self.assertIn(b"sq(x: f32): f32",answer)
        for path in (self.src,self.canonical):
            out = Path(str(path)+".out")
            command(ROOT/"metallang","build",path,"--io","-o",out)
            self.assertEqual(command(out).stdout,b"-9")

    def test_unsigned_literals_and_annotations(self):
        source = (b"task{words a:u64[2];proc f(x:u64):u64{return bxor(x,18446744073709551615u);}"
                  b"proc main(){a[0]=f(1u);number(1,a[0]);return 0;}}")
        answer = self.formatted(source)
        self.assertIn(b"18446744073709551615u", answer)
        self.assertIn(b"f(x: u64): u64", answer)
        for path in (self.src,self.canonical):
            executable = Path(str(path)+".out")
            command(ROOT/"metallang","build",path,"--io","-o",executable)
            self.assertEqual(command(executable).stdout,b"18446744073709551614")

    def test_scalar_updates(self):
        source = (b"task{proc main(){var x=21;x+=-1;x-=3+4;x*=2+1;"
                  b"x/=10-7;x%=2*5;number(1,x);return 0;}}")
        result = self.formatted(source)
        for line in (b"x += -1;", b"x -= 3 + 4;", b"x *= 2 + 1;",
                     b"x /= 10 - 7;", b"x %= 2 * 5;"):
            self.assertIn(line, result)
        for path in (self.src, self.canonical):
            binary = path.with_suffix(".out")
            command(ROOT/"kern", "build", path, "--io", "-o", binary)
            self.assertEqual(command(binary).stdout, b"3")

    def test_pure(self):
        source = b""" # Pure example  \r\nfn choose ( x : i32,a:bool ) : i64 req x>= -20=
        {let v = [1 , 2 ,3];if !a||x <0{v[ 0 ]}else{x - -1}}
        law good ( )=choose(4,true)==5"""
        self.assertEqual(self.formatted(source), b"""# Pure example
fn choose(x: i32, a: bool): i64 req x >= -20 = {
  let v = [1, 2, 3];
  if !a || x < 0 {
    v[0]
  } else {
    x - -1
  }
}
law good() = choose(4, true) == 5
""")
        self.assertEqual(self.formatted(b"fn return(x)=x fn main(x)=return(x)-1"),
                         b"fn return(x) = x\n\nfn main(x) = return(x) - 1\n")
        self.assertEqual(self.formatted(b'raw fn main(x)=asm(x)"add rax, rax"'),
                         b'raw fn main(x) = asm(x) "add rax, rax"\n')

    def test_premises(self):
        source = (b"fn axiom(x)=x axiom valid(x)=axiom(x)>0 "
                  b"law test(x)assuming(valid(x))=x>0")
        self.assertEqual(self.formatted(source), b"fn axiom(x) = x\naxiom valid(x) = axiom(x) > 0\n"
                         b"law test(x) assuming (valid(x)) = x > 0\n")

    def test_patterns(self):
        source = b"enum K{X,Y}fn main()=match(K . X){K . Y:2,X:-1}"
        self.assertEqual(self.formatted(source), b"""enum K {
  X, Y
}

fn main() = match (K.X) {
  K.Y: 2, X: -1
}
""")

    def test_task(self):
        source = (b'task( 1 ){buf b [ 8 ];proc main( ){# phase 1\n'
                  b'try let fd=dir( b,1,0 )else{warn("a  b // #{}");return -1;}'
                  b'// data\nclose(fd);return 0;}}')
        self.assertEqual(self.formatted(source), b"""task(1) {
  buf b[8];

  proc main() {  # phase 1
    try let fd = dir(b, 1, 0) else {
      warn("a  b // #{}");
      return -1;
    }  // data
    close(fd);
    return 0;
  }
}
""")
        self.assertEqual(self.formatted(b'task net{proc main(){return 0;}}'),
                         b'task net {\n  proc main() {\n    return 0;\n  }\n}\n')

    def test_task_after_law(self):
        self.assertEqual(self.formatted(b"law k()=1==1 task{proc main(){return -1;}}"),
                         b"law k() = 1 == 1\ntask {\n  proc main() {\n    return -1;\n  }\n}\n")
        self.assertEqual(self.formatted(b"fn task(x)=x fn main()=task(4)"),
                         b"fn task(x) = x\n\nfn main() = task(4)\n")

    def test_lexical_boundaries(self):
        self.assertEqual(self.formatted(b"fn main(x)=x / /x < =x ! = x & & x | | x"),
                         b"fn main(x) = x / / x < = x ! = x & & x | | x\n")
        self.assertEqual(self.formatted(b' # \xff }}\r\n // end \t'), b'# \xff }}\n// end\n')
        for data in (b"", b" \t\n\n\r", b"x // comment\n + y", b"x/ // foo\n-5",
                     b'fn k(x)=x / 2 # tail\n', b'"// \xff  \\" # test', b'{}{}',
                     b'fn x()=a123 45 a 123_4', b'if ! !x {1} else {-1}'):
            with self.subTest(data=data):
                self.formatted(data)
        units = [b"=", b">", b"<", b"!", b"&", b"|", b"/", b"-", b"+",
                 b"==", b"!=", b"<=", b">=", b"&&", b"||", b"_x", b"4", b'"//"']
        self.formatted(b";".join(a + b" " + b for a, b in product(units, repeat=2)))

    def test_limits(self):
        for data in (b"#" + b"a" * (MAX_SOURCE-2) + b"\n",
                     b'"' + b"x" * 1024 + b'"' + b"\n", b"a" * 1024 + b"\n",
                     b"1" * 1024 + b"\n"):
            self.assertEqual(self.formatted(data), data)

    def test_rejects_without_partial_output(self):
        invalid = [
            b"abc\x00fn", b"# comment\x00", b'"abc', b'"a\nb"', b"([)]", b"{", b"]",
            b"fn a()=1\nfn main()={x)", b"x\xff", b"0" * 1025, b"_" * 1025,
            b'"' + b"x" * 1025 + b'"', b"x " * MAX_SOURCE,
            b"{" * 2400 + b"}" * 2400, b"#" * MAX_SOURCE,
        ]
        for data in invalid:
            with self.subTest(start=data[:30], size=len(data)):
                self.src.write_bytes(data)
                for flags in ((), ("--check",)):
                    failed = command(FMT, *flags, self.src, status=2)
                    self.assertEqual(failed.stdout, b"")
                    self.assertTrue(failed.stderr)
                self.assertEqual(self.src.read_bytes(), data)

    def test_errors(self):
        for args in [(), ("--check",), ("x", "y"), (self.src,), (self.folder,)]:
            self.assertTrue(command(FMT, *args, status=2).stderr)
        self.src.write_bytes(b"fn main()=42")
        with open("/dev/full", "wb") as sink:
            self.assertTrue(command(FMT, self.src, stdout=sink, status=2).stderr)
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as sink:
            self.assertTrue(command(FMT, self.src, stdout=sink, status=2).stderr)

    def test_repository(self):
        rng = random.Random(0x464D54)
        examples = sorted((ROOT / "examples").glob("*.kn"))
        utilities = sorted((ROOT / "utilities").glob("*.kn"))
        self.assertTrue({"lgrep", "lls", "lfind", "lfetch"} <= {p.stem for p in utilities})
        for path in examples + utilities:
            with self.subTest(path=path.name):
                original = path.read_bytes()
                self.formatted(original)
                # Scramble every token gap. Newlines must still end comments.
                messy = b"".join(text + (b"\n" if kind == "comment" else rng.choice(
                    (b" ", b"\r\n", b" \t", b"\n\n", b"   "))) for kind, text in tokens(original))
                self.formatted(messy)

    def test_native_bytes(self):
        # The two source trees must yield identical machine bytes. For the
        # network task compare the native KTM input to the dynamic host.
        aliases = {"laws.kn": "clamp", "ceiling.laws.kn": "clamp", "outlier.laws.kn": "anomaly"}
        for directory in ("examples", "utilities"):
            folder = ROOT / directory
            paths = sorted(folder.glob("*.kn"))
            laws = {}
            programs = []
            for path in paths:
                (self.folder / path.name).write_bytes(command(FMT, path).stdout)
                if path.name == "laws.kn" or path.name.endswith(".laws.kn"):
                    owner = aliases.get(path.name, path.name.removesuffix(".laws.kn"))
                    self.assertIn(folder / (owner + ".kn"), paths, f"unpaired laws in {path}")
                    laws.setdefault(owner, []).append(path.name)
                else:
                    programs.append(path)
            for path in programs:
                if path.stem in ("induction", "sequences", "sets"):
                    for p in (path, self.folder / path.name):
                        command(ROOT / "metallang", "check", p, "--no-solver")
                        command(ROOT / "metallang-cross", "check", p, "--no-solver", "--target", "aarch64")
                    continue
                if path.stem == "math":
                    answers = []
                    for p in (path, self.folder / path.name):
                        command(ROOT / "metallang", "check", p)
                        answers.append(command(ROOT / "metallang", "smt", p).stdout)
                    self.assertEqual(*answers)
                    continue
                for target in ("x86_64", "aarch64"):
                    if (path.stem == "raw-arm" and target != "aarch64" or
                            path.stem == "raw" and target != "x86_64"):
                        continue
                    if target == "aarch64" and path.stem in ("save", "spawn", "jsonl"):
                        continue
                    flags = []
                    if directory == "utilities" or path.stem in (
                            "argument", "sum64", "sumtext", "pack64", "count32", "join32", "borrows",
                            "writeback", "radix", "debug", "records", "workers", "pool", "mesh", "utf8",
                            "jsonl", "spawn", "save", "linecount", "normalize"):
                        flags.append("--io")
                        if path.stem == "save":
                            flags.append("--files")
                        if path.stem == "spawn":
                            flags.append("--spawn")
                        if path.stem in ("lfind", "lgrep", "workers", "pool"):
                            flags.append("--workers")
                        if path.stem == "lfetch":
                            flags.append("--net")
                    elif path.stem in ("raw", "raw-arm"):
                        flags.append("--raw")
                    elif path.stem == "parallel":
                        flags.append("--parallel")
                    for law in laws.get(path.stem, [None]):
                        with self.subTest(path=path.name, target=target, law=law):
                            self.compare_bytes(path, target, flags, law)

    def compare_bytes(self, path, target, flags, law):
        compiler = ROOT / ("metallang" if target == "x86_64" else "metallang-cross")
        output = self.folder / "binary"
        binaries = []
        for source in (path, self.folder / path.name):
            contract = ("--strict", "--laws", source.with_name(law)) if law else ()
            if path.stem == "digit":
                policy = self.folder / "reviewed.json"
                policy.write_bytes(command(compiler, "assumptions", source, "--target", target).stdout)
                contract = ("--policy", policy)
            command(compiler, "build", source, "--target", target, *flags, *contract, "-o", output)
            data = output.read_bytes()
            self.assertEqual(data[:4], b"KTM1" if path.stem == "lfetch" else b"\x7fELF")
            self.assertEqual(int.from_bytes(data[18:20], "little"), 62 if target == "x86_64" else 183)
            binaries.append(data)
        self.assertEqual(*binaries)


if __name__ == "__main__":
    unittest.main()
