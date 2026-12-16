"""Lexical borrow policy, whole-procedure effects and compiled execution."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ("x86_64", "aarch64")
THEOREMS = ("initial_safe admitted_read parent_frozen exclusive_suspends parent_weaker "
            "old_writer old_reader enter_safe leave_exact mask_pair transitive_bit conflict "
            "nested_mask call_denied").split()


def task(storage, body, procs=""):
    return f"task {{ {storage} {procs} proc main(){{ {body} return 0; }} }}"


class TaskCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/"build")
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.src = self.work/"example.kn"
        self.dest = self.work/"image"

    def build(self, source, arch, error=None, flags=()):
        self.src.write_text(source)
        self.dest.write_bytes(b"old")
        tool = ROOT/("kern" if arch == "x86_64" else "kern-cross")
        cmd = [tool, "--json", "build", self.src, "--target", arch, "--io", "--no-solver",
               *flags, "-o", self.dest]
        result = subprocess.run(cmd, capture_output=True, timeout=10)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.returncode, int(error is not None), (result.stderr, source[:300]))
        if error is not None:
            self.assertEqual(self.dest.read_bytes(), b"old")
            detail = json.loads(result.stderr)
            self.assertEqual((detail["level"], detail["code"]), ("error", error), (source[:300], detail))
            return detail["message"]
        self.assertEqual(result.stderr, b"")

    def execute(self, arch, expected, args=(), status=0):
        prefix = ["qemu-aarch64-static"] if arch == "aarch64" else []
        result = subprocess.run([*prefix, self.dest, *args], capture_output=True, timeout=10)
        err = b"kern: task failed (I/O, range or overflow)\n" if status else b""
        self.assertEqual((result.returncode, result.stdout, result.stderr), (status, expected, err))


class Borrowing(TaskCase):
    def test_scopes_and_symbols(self):
        src = """task {
          words pixels:u64[2]; var scale:f64;
          proc borrow(){return 3;}
          proc main(){
            borrow var edit=pixels {
              edit[1]=u64(borrow());
              borrow view=edit { number(1,view[1]); }
              edit[1]=wrap_add(edit[1],2u);
            }
            borrow var f=scale { f=f64(pixels[1]); }
            number(1,i64(scale));
            return 0;
          }
        }"""
        for arch in TARGETS:
            self.build(src, arch)
            self.execute(arch, b"35")
            symbols = subprocess.check_output([ROOT/"kern-cross", "symbols", self.src, "--target", arch, "--io"])
            rows = {s["name"]:s for s in map(json.loads, symbols.splitlines()) if s["owner"]=="main"}
            for key, mode, sort, count in [
                    ("edit","borrow var","u64",2), ("view","borrow","u64",2), ("f","borrow var","f64",0)]:
                row = rows[key]
                self.assertEqual((row["kind"],row["type"],row["count"]), (mode,sort,count))
                self.assertTrue(all(row[f] is None for f in ("frame","register","offset")))
                self.assertTrue(src[row["byte"]:].startswith(key))

    def test_disjoint_and_transitive(self):
        # Read and write bits at both ends of each of the first four words.
        roots = (0, 1, 30, 31, 32, 33, 62, 63, 64, 95, 96, 127)
        decl = "".join(f"var x{i};" for i in range(128))
        use = "number(1," + "+".join(f"x{i}" for i in range(128)) + ");"
        for arch in TARGETS:
            for i in roots:
                j = (i+1) % 128
                fns = f"""proc readCell(){{ return x{i}; }}
                          proc writeCell(){{ x{i}=1; return 0; }}
                          proc outer(){{ if argc()>2 {{ writeCell(); }} return readCell(); }}"""
                shared = f"borrow r=x{i} {{ number(1,r+readCell()); }}"
                other = f"borrow var w=x{j} {{ w=outer(); }}"
                ok = task(decl, shared + other + use, fns)
                self.build(ok, arch)
                self.execute(arch, b"00")
                for w, conflict in ((f"borrow var r=x{i} {{ number(1,r+readCell()); }}","readCell"),
                                    (f"borrow r=x{i} {{ number(1,r+outer()); }}","outer")):
                    msg = self.build(task(decl, w+other+use, fns), arch, "E98")
                    self.assertEqual(msg, f"call to {conflict} conflicts with active borrow of x{i}")

    def test_last_effect_word(self):
        # Fill 4096 symbol slots with globals, two procedures and an alias.
        last = 4092
        storage = "".join(f"var x{i};" for i in range(last+1))
        read = "".join(f"number(1,x{i});" for i in range(last))
        setter = f"proc change(){{ x{last}=7; return x{last}; }}"
        body = f"borrow r=x{last} {{ number(1,r+change()); }}" + read
        for arch in TARGETS:
            msg = self.build(task(storage, body, setter), arch, "E98")
            self.assertEqual(msg, f"call to change conflicts with active borrow of x{last}")
            adjacent = body.replace(f"r=x{last}", f"r=x{last-1}")
            self.build(task(storage, adjacent, setter), arch)
            self.execute(arch, b"7" + b"0"*last)

    def test_nested_mask_and_early_returns(self):
        procs = """proc bump(){ first=1; return 0; }
                   proc peek(){ return second; }
                   proc use(n){
                     borrow a=first {
                       borrow var b=second { b=n+a; }
                       if n==0 {return peek();}
                       number(1,a);
                     }
                     return bump();
                   }"""
        text = task("var first; var second;", "number(1,use(0)+use(1)+first);", procs)
        for arch in TARGETS:
            self.build(text, arch)
            self.execute(arch, b"01")
            self.build(text.replace("return peek()", "return bump()"), arch, "E98")
            self.build(text.replace("b=n+a", "b=peek()+a"), arch, "E98")
            self.build(text.replace("b=n+a", "b=bump()+a"), arch, "E98")
            self.build(text.replace("b=n+a", "b=second+a"), arch, "E96")

    def test_errors(self):
        cases = [
            ("var n=0; borrow x=n {number(1,x);}", "E95"),
            ("borrow x=b {number(1,len(x));} number(1,len(x));", "E17"),
            ("borrow x=b {borrow var y=x {y[0]=1;}}", "E97"),
            ("borrow x=b {borrow x=b {number(1,len(x));}}", "E15"),
            ("borrow x=b {number(1,b[0]);}", "E16"),
            ("borrow var x=b {number(1,len(b));}", "E96"),
            ("borrow var x=b {x[0]=b[1];}", "E96"),
            ("borrow x=b {x[0]=1;}", "E97"),
            ("borrow var x=b {borrow var y=x {x[0]=y[0];}}", "E96"),
            ("borrow x=b {number(1,x);}", "E02"),
            ("borrow var x=b {number(1,len(x));} else {return 1;}", "E71"),
        ]
        for arch in TARGETS:
            for body, code in cases:
                with self.subTest(arch=arch, body=body):
                    self.build(task("buf b[8];", body), arch, code)
            text = task("buf b[8];", "borrow x=b {number(1,x[9]);}")
            self.build(text, arch)
            self.execute(arch, b"", status=2)
            text = task("buf b[8];", "borrow var x=b {x[0]=256;}")
            self.build(text, arch)
            self.execute(arch, b"", status=2)

    def test_io_roles(self):
        # Each write must be rejected through a shared borrow. A read must
        # still conflict with a separate exclusive borrower of that storage.
        writers = ["number(1,arg(1,x));", "number(1,read(0,x,0,1));",
                   "try let n=arg(1,x) else{return 1;} number(1,n);",
                   "number(1,put(x,0,\"x\"));", "number(1,putnum(x,0,10u));",
                   "copybytes(x,0,b,0,1);", "store64(x,0,5u);",
                   "try let n=entries(0,x) else{return 1;} number(1,n);",
                   "try let n=target(b,1,x) else{return 1;} number(1,n);"]
        readers = ["write(1,x,0,0);", "number(1,load64(x,0));", "number(1,open(x,0));",
                   "number(1,findbyte(x,0,0,1));", "number(1,rfindbyte(x,0,0,1));",
                   "number(1,countbyte(x,0,1,1));", "number(1,findbytes(b,0,1,x,0,1));",
                   "number(1,findbytes(x,0,1,b,0,1));", "if is(x,0,\"\") {return 1;}",
                   "try let n=dir(x,0,0) else{return 1;} number(1,n);",
                   "try let n=childdir(0,x,0,1) else{return 1;} number(1,n);"]
        for arch in TARGETS:
            for operation in writers + readers:
                body = "borrow x=b {"+operation+"}"
                self.build(task("buf b[16];",body),arch,"E97" if operation in writers else None)
                blocked = "borrow var y=b {"+operation.replace("x","b")+"}"
                self.build(task("buf b[16];",blocked), arch, "E96")
            for expr in ("meta(b,0,0,x)", "dirmeta(0,x)", "childmeta(0,b,0,1,x)",
                         "diskmeta(b,0,0,x)", "childdisk(0,b,0,1,x)"):
                program = task("buf b[8]; words info[10];", "borrow x=info {try "+expr+" else{return 2;}}")
                self.build(program,arch,"E97")
            for loan, name, error in (("x=b", "x", None), ("var x=b", "b", "E96")):
                program = task("buf b[8]; words info[10];", "borrow "+loan+" {try childmeta(0," +
                               name+",0,1,info) else{return 2;}}")
                self.build(program,arch,error)
                self.build(program.replace("childmeta", "childdisk"),arch,error)
            text = task("buf b[16]; buf dst[16];", """
                borrow var m=b {store64(m,0,123u);}
                borrow r=b {copybytes(dst,0,r,0,8);}
                number(1,load64(dst,0));""")
            self.build(text,arch)
            self.execute(arch,b"123")

    def test_recoverable_argument_effects(self):
        # Evaluate an effectful index once. Both outcomes keep the borrow active.
        index = "proc selectArg(){ byte(1,35); return 1; }"
        body = """
            b[0]=65;
            borrow var out=b {
                try let n=arg(selectArg(),out) else {
                    byte(1,out[0]); number(1,errno()); return 0;
                }
                write(1,out,0,n);
            }
            byte(1,b[0]);"""
        parse = "proc parseArg(){ try let n=arg(1,b) else{return 0;} return n; }"
        indirect = "borrow view=b { number(1,view[0]+parseArg()); }"
        for arch in TARGETS:
            for flags in ((), ("--opt",)):
                self.build(task("buf b[4];", body, index), arch, flags=flags)
                for args, expected in (([],b"#A22"), ([""],b"#A"),
                                       (["text"],b"#textt"), (["extra"],b"#A7")):
                    self.execute(arch, expected, args)
                stale = body.replace("out[0]", "b[0]")
                self.build(task("buf b[4];", stale, index), arch, "E96", flags)
                self.build(task("buf b[4];", indirect, parse), arch, "E98", flags)

    def test_overlapping_copy(self):
        body = """
            borrow var dst=b {
                let n=arg(1,dst);
                copybytes(dst,1,dst,0,n-1);
                write(1,dst,0,n);
                copybytes(dst,0,dst,1,n-1);
                write(1,dst,0,n);
                copybytes(dst,n,dst,n,0);
            }"""
        for arch in TARGETS:
            self.build(task("buf b[4];", body), arch)
            self.execute(arch, b"aabcabcc", ["abcd"])
            self.execute(arch, b"ff", ["f"])
            self.execute(arch, b"", [""], status=2)
            stale = body.replace("dst,1,dst,0", "dst,1,b,0")
            self.build(task("buf b[4];", stale), arch, "E96")

    def test_worker_callbacks(self):
        for arch in TARGETS:
            for kind in ("workers", "ordered", "sumjobs"):
                job = """proc inspect(){return data[0];}
                         proc job(i,n){if i+inspect()>=n {return 1;} return 0;}"""
                text = task("buf data[1];", "borrow x=data {number(1,x[0]+"+kind+"(2,job));}", job)
                self.build(text, arch, flags=("--workers",))
                self.execute(arch, b"0")
                self.build(text.replace("borrow x", "borrow var x"), arch, "E98", ("--workers",))
                self.build(text.replace("return data[0]", "data[0]=1; return data[0]"),
                           arch, "E98", ("--workers",))

    def test_network_types_only(self):
        for arch in TARGETS:
            for op in range(11):
                readback = op in (3,10)
                assign = "let n=" if readback else ""
                use = "number(1,n);" if readback else ""
                stmt = f"try {assign}net({op},r,1,0) else{{return 1;}} {use}"
                text = task("buf b[64];","borrow r=b {"+stmt+"}").replace("task {","task net {")
                self.build(text,arch,"E97" if readback else None,("--net",))
                self.build(text.replace("borrow r", "borrow var r"),arch,flags=("--net",))

    def test_permission_sequences(self):
        # Enumerate every legal acquisition through depth three, then
        # attempt each terminal read and write. The oracle tracks a set
        # of readable names and at most one writer, without loan counts.
        def explore(names, readers, writer, shared, start):
            for name in names:
                for mut in (False, True):
                    accepted = name == writer if mut else name in readers
                    code = None if accepted else ("E97" if mut and name in shared else "E96")
                    op = f"{name}=9;" if mut else f"number(1,{name});"
                    end = "}"*(len(names)-1) + "number(1,root);"
                    text = task("var root;", start+op+end)
                    expect = b"0"*(len(names)-1) + (b"9" if mut else b"00")
                    yield text, code, expect
                    if not accepted or len(names) >= 4:
                        continue
                    new = f"x{len(names)}"
                    intro = "borrow " + ("var " if mut else "") + new + "=" + name
                    inner = start + intro + " { number(1," + new + ");"
                    yield from explore(names+[new], {new} if mut else readers | {new},
                                       new if mut else None, shared if mut else shared | {new}, inner)
        cases = list(explore(["root"], {"root"}, "root", set(), ""))
        self.assertEqual((len(cases), sum(c is None for _, c, _ in cases)), (114, 50))
        self.assertEqual(len({src for src, _, _ in cases}), len(cases))
        for arch in TARGETS:
            for src, code, expected in cases:
                self.build(src, arch, code)
                if code is None:
                    self.execute(arch, expected)
        print(len(cases), "direct access traces per target", sum(c is None for _, c, _ in cases), "accepted")

    def test_model(self):
        lean = Path(shutil.which("lean")).resolve()
        text = (ROOT/"proofs/Borrows.lean").read_text()
        self.assertEqual(re.findall(r"^theorem (\w+)", text, re.M), THEOREMS)
        audit = "".join(f"#print axioms Borrows.{key}\n" for key in THEOREMS)
        (self.work/"Borrows.lean").write_text(text+audit)
        opts = dict(cwd=self.work, env=dict(os.environ, LEAN_PATH=str(self.work)), text=True, timeout=60)
        log = subprocess.check_output([lean, "-j1", "-t0", "-DwarningAsError=true", "-o",
                                       "Borrows.olean", "Borrows.lean"], **opts)
        for key in THEOREMS:
            allowed = "propext" if key in ("initial_safe","exclusive_suspends") else "propext, Quot.sound"
            self.assertIn(f"'Borrows.{key}' depends on axioms: [{allowed}]", log.splitlines())
        log = subprocess.check_output([lean.with_name("leanchecker"), "-v", "Borrows"],
                                      stderr=subprocess.STDOUT, **opts)
        self.assertIn("replaying Borrows", log)
        # Try four false conclusions using the same model and kernel.
        lies = ["read (parent ⟨0, true, 0⟩ true)", "write (parent ⟨0, true, 0⟩ false)",
                "write (child ⟨0, true, 0⟩ false)", "(mask 31 true).getLsbD 63 = false"]
        for statement in lies:
            expose = "" if statement.startswith("(") else "  unfold Borrows."+statement.split()[0]+"\n"
            (self.work/"Invalid.lean").write_text(
                "import Borrows\nopen Borrows\nexample : "+statement+" := by\n"+expose+"  decide\n")
            bad = subprocess.run([lean, "-j1", "Invalid.lean"], capture_output=True, **opts)
            self.assertEqual(bad.returncode, 1)
            self.assertIn("proved that the proposition", bad.stdout)
            self.assertTrue(bad.stdout.strip().endswith("is false"), bad.stdout)
        print(len(THEOREMS), "borrow theorems replayed and", len(lies), "refutations")

    def test_example(self):
        for arch in TARGETS:
            self.build((ROOT/"examples/borrows.kn").read_text(), arch)
            for arg in (b"", b"Here IS An EXAMPLE", b"\x80AC\xff", b"A"*4096):
                self.execute(arch, arg.lower()+b"\n", [arg])

    def test_manual(self):
        section = (ROOT/"docs/tasks.md").read_text().split("## Borrowing task storage\n", 1)[1]
        src = section.split("```metallang\n", 1)[1].split("```", 1)[0]
        for arch in TARGETS:
            self.build(src, arch)
            for arg in (b"", b"Example", b"X"*64):
                self.execute(arch, arg+b"\n", [arg])
            move = src.replace("text[0] = 10;", "").replace("write(1,", "text[0] = 10; write(1,")
            self.build(move, arch, "E96")
            self.build(move.replace("text[0]", "view[0]"), arch, "E97")
            self.build(src.replace("0, n);", "0, len(line));"), arch, "E96")


if __name__ == "__main__":
    unittest.main()
