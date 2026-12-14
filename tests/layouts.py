"""Check Kern record layout, serialization and reads against independent C objects."""
import json
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

from recheck_proofs import ROOT, load_region, run

TARGETS = ("x86_64", "aarch64")
TYPES = ("u8", "i8", "u16", "i16", "u32", "i32", "u64", "i64")
TRAP = b"kern: task failed (I/O, range or overflow)\n"


def limits(kind):
    width = int(kind[1:])
    top = 1 << (width - int(kind.startswith("i")))
    return (-top if kind.startswith("i") else 0), top-1


def specimen():
    """No expected offsets, padding or record sizes come from the Kern compiler."""
    rng = random.Random(6301)
    c, declarations, storage, body, metadata, observed = [], [], [], [], [], []
    for t in TYPES:
        c.append(f"typedef __{'U' if t[0]=='u' else ''}INT{t[1:]}_TYPE__ {t};")
    c.append("typedef struct { i8 sign; u64 bits; u16 code; } Child;")
    declarations.append("layout Child { sign: i8, bits: u64, code: u16 }")
    for k in range(32):
        tag, buf = f"R{k}", f"b{k}"
        kinds = rng.choices(TYPES, k=rng.randint(1, 10))
        if k % 3 == 0:
            kinds.insert(rng.randrange(len(kinds)+1), "Child")
        fields = [(f"f{j}", t) for j, t in enumerate(kinds)]
        members = [(n+s, u) for n, t in fields for s, u in
                   (((".sign", "i8"), (".bits", "u64"), (".code", "u16"))
                    if t == "Child" else (("", t),))]
        c.append("typedef struct { " + " ".join(f"{t} {n};" for n,t in fields) + f" }} {tag};")
        declarations.append(f"layout {tag} {{" + ",".join(f"{n}:{t}" for n,t in fields) + "}")
        storage.append(f"buf {buf}: {tag}[2];")
        metadata.extend([f"sizeof({tag})", f"_Alignof({tag})"])
        metadata.extend(f"__builtin_offsetof({tag},{n})" for n,_ in members)
        for prop in ["size", "align", *(f"offset({n})" for n,_ in members)]:
            body.append(f"number(1,{tag}.{prop}); byte(1,10);")
        # First import the C representation, then rebuild it in fresh storage.
        storage.append(f"buf src{k}: {tag}[2];")
        size = f"{tag}.size*2"
        body.append(f"if read(0,src{k},0,{size})!={size} {{return 1;}}")
        rows = []
        for idx in range(2):
            row = []
            for n,t in members:
                lo, hi = limits(t)
                v = rng.choice([lo, hi, rng.randint(lo, hi)])
                value = str(v) + ("u" if t == "u64" else "")
                literal = "(-9223372036854775807LL-1)" if v == -(2**63) else str(v)+("ULL" if t[0]=="u" else "LL")
                row.append(f".{n}={literal}")
                body.append(f"if src{k}[{idx}].{n}!={value} {{return 2;}}")
                body.append(f"{buf}[{idx}].{n}={value};")
            rows.append("{" + ",".join(row) + "}")
        c.append(f'const {tag} v{k}[2] __attribute__((section(".r{k}")))={{' + ",".join(rows) + "};")
        observed.append(f"write(1,{buf},0,{size});")
    c.append('const u32 info[] __attribute__((section(".info")))={' + ",".join(metadata) + "};")
    source = declarations + ["task {"] + storage + ["proc main(){"] + body + observed + ["return 0;} }"]
    return "\n".join(c), "\n".join(source)


class Layouts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.exe = self.work/"image"
        self.src = self.work/"case.kn"

    def compile(self, arch, *flags):
        run(self.work, ROOT/"kern-cross", "build", self.src, "--target", arch, *flags, "-o", self.exe)
        return [*(["qemu-aarch64-static"] if arch == "aarch64" else []), self.exe]

    def execute(self, cmd, data=b"", status=0, out=b""):
        p = subprocess.run(cmd, input=data, capture_output=True, timeout=10)
        self.assertEqual((p.returncode, p.stderr), (status, TRAP if status == 2 else b""))
        self.assertEqual(p.stdout, out)

    def test_c_abi(self):
        c, source = specimen()
        self.src.write_text(source)
        (self.work/"values.c").write_text(c)
        sections = ["info", *(f"r{k}" for k in range(32))]
        for arch in TARGETS:
            cmd = self.compile(arch, "--io", "--no-solver")
            compilers = [["clang", "--target="+arch+"-linux-gnu"]]
            if arch == "x86_64":
                compilers.append(["gcc"])
            for cc in compilers:
                with self.subTest(arch=arch, cc=cc):
                    run(self.work, *cc, "-std=c11", "-Werror", "-c", "values.c", "-o", "values.o")
                    dumps = [f"--dump-section=.{s}={s}" for s in sections]
                    run(self.work, "objcopy", "-I", "elf64-little", *dumps, "values.o", "copy.o")
                    values = b"".join((self.work/s).read_bytes() for s in sections[1:])
                    words = struct.iter_unpack("<I", (self.work/"info").read_bytes())
                    info = b"".join(f"{n}\n".encode() for n, in words)
                    self.execute(cmd, values, out=info+values)
                    damaged = bytearray(values)
                    damaged[0] ^= 1
                    result = subprocess.run(cmd, input=damaged, capture_output=True, timeout=10)
                    self.assertEqual((result.returncode, result.stderr), (2, b""))

    def test_numeric_limits(self):
        for t in TYPES[:6]:
            lo, hi = limits(t)
            self.src.write_text(f"""layout R {{ x: {t} }}
            task {{ buf a: R[1]; proc main() {{
              if argc()==1 {{ a[0].x={lo}; }} else {{ a[0].x={hi}; }}
              number(1,a[0].x); return 0; }} }}""")
            for arch in TARGETS:
                cmd = self.compile(arch, "--io")
                self.execute(cmd, out=str(lo).encode())
                self.execute([*cmd, "hi"], out=str(hi).encode())
            for value in [lo-1, hi+1]:
                self.src.write_text(f"layout R {{ x: {t} }} task {{ buf a:R[1]; proc main(){{"
                                    f"a[0].x={value}; number(1,a[0].x); return 0; }} }}")
                for arch in TARGETS:
                    self.execute(self.compile(arch, "--io"), status=2)

    def test_reflection_and_symbols(self):
        prefix = "layout Part { code:u16, mark:i8 } layout Box { flag:u8, data:Part, read:u64 }\n"
        law = "law extent() = Box.offset(data.mark)==4 && Box.size==16 && Box.align==8 && main()==18"
        for arch in TARGETS:
            self.src.write_text(prefix+"fn main()=Box.size+Box.offset(data)\n"+law)
            self.execute(self.compile(arch), out=b"18\n")
            self.src.write_text(self.src.read_text().replace("==4", "==5"))
            bad = run(self.work, ROOT/"kern-cross", "check", self.src, "--target", arch, status=1)
            self.assertIn(b"E34 law is false", bad.stderr)
            self.src.write_text(prefix + "task {buf r:Box[3];proc main(){"
                                "borrow var item=r {item[1].read=7u;} number(1,r[1].read);return 0;}}")
            rows = run(self.work, ROOT/"kern-cross", "symbols", self.src, "--io", "--target", arch)
            syms = {v["name"]:v for v in map(json.loads, rows.stdout.splitlines())}
            for name, offset in [("flag", 0), ("data", 2), ("read", 8)]:
                row = syms[name]
                self.assertEqual((row["owner"], row["kind"], row["offset"]), ("Box", "field", offset))
            for n in ["item", "r"]:
                self.assertEqual((syms[n]["type"], syms[n]["count"]), ("Box", 3))
            self.execute(self.compile(arch, "--io"), out=b"7")

    def test_example_and_partial_input(self):
        for arch in TARGETS:
            self.src.write_bytes((ROOT/"examples/records.kn").read_bytes())
            cmd = self.compile(arch, "--io", "--no-solver")
            data = struct.pack("<H6xQi4x", 517, 2**64-1, -7)
            self.execute(cmd, data, out=b"517 18446744073709551615 -7\n")
            rejected = subprocess.run(cmd, input=data[:-1], capture_output=True, timeout=10)
            self.assertEqual((rejected.returncode, rejected.stdout, rejected.stderr),
                             (2, b"", b"incomplete sample\n"))
            # Import just two bytes of padding and part of the value. A
            # subsequent narrow store must not change imported padding.
            self.src.write_text("""layout R { a:i8,b:u32 }
            task {buf data:R[2];proc main(){
              let n=read(0,data,10,4);
              data[1].a=-1;
              number(1,n); number(1,data[1].b);
              write(1,data,8,8);return 0;
            }}""")
            self.execute(self.compile(arch, "--io"), b"AB\x34\x12",
                         out=b"44660\xff\0AB\x34\x12\0\0")

    def test_copyrows(self):
        # Nonzero padding, nested records, distinct capacities and both overlap
        # directions. The reference reads the whole source slice first.
        payload = random.Random(249).randbytes(96)
        source = """layout Child { copyrows:u8, key:u32 }
        layout R { x:Child, stamp:i64 }
        task { buf data:R[6]; buf dest:R[3];
          proc start(){return 2;}
          proc main(){
            if read(0,data,0,96)!=96 {return 3;}
            borrow var a=data {
              copyrows(a,start(),a,0,4);
              write(1,a,0,96);
              copyrows(a,0,a,1,5);
              copyrows(a,2,a,2,4);
            }
            borrow s=data {copyrows(dest,0,s,3,3);}
            copyrows(dest,3,data,6,0);
            write(1,data,0,96);
            write(1,dest,0,48);
            return 0;
          }}"""
        right = payload[:32] + payload[:64]
        left = right[16:] + right[-16:]
        self.src.write_text(source)
        for arch in TARGETS:
            for flags in ((), ("--opt",)):
                self.execute(self.compile(arch, "--io", *flags), payload,
                             out=right+left+left[48:])

    def test_copyrows_strides(self):
        for stride, kind, fields in [(1,"u8",1), (3,"u8",3), (8,"i64",1), (24,"i64",3),
                                     (128,"i64",16)]:
            members = ",".join(f"x{i}:{kind}" for i in range(fields))
            size = stride*20
            data = random.Random(stride).randbytes(size)
            self.src.write_text(f"""layout R {{{members}}}
              task {{ buf a:R[20]; proc main(){{
                if read(0,a,0,{size})!={size} {{return 3;}}
                copyrows(a,1,a,0,19);write(1,a,0,{size});
                copyrows(a,0,a,1,19);write(1,a,0,{size});return 0;
              }}}}""")
            right = data[:stride]+data[:-stride]
            left = right[stride:]+right[-stride:]
            for arch in TARGETS:
                self.execute(self.compile(arch, "--io", "--opt"), data, out=right+left)

    def test_copyrows_limits(self):
        for limit in (4095, 4096, 4097, 65536, 16777216):
            source = f"""layout R {{x:u8}} task {{buf a:R[{limit}];
              proc main(){{copyrows(a,{limit},a,{limit},0);return 0;}}}}"""
            for flags in ((), ("--opt",)):
                self.src.write_text(source)
                self.execute(self.compile("aarch64", "--io", *flags))
                self.src.write_text(source.replace(f"a,{limit},0", f"a,{limit+1},0"))
                self.execute(self.compile("aarch64", "--io", *flags), status=2)

    def test_copyrows_boundaries(self):
        prefix = """layout A { a:i64,b:i64 } layout B { a:i64,b:i64 }
        task {buf d:A[3];buf s:A[5];
          proc change(){copyrows(d,0,s,0,1);return 0;}
          proc main(){"""
        extra = "buf other:B[3];buf plain[48];words w[6];"
        for call,code in [
                ("d,0,other,0,1", "E74"), ("plain,0,s,0,1", "E74"),
                ("d,0,w,0,1", "E74"), ("d,0,plain,0,1", "E74"),
                ("d,0,s,0,1u", "E10"), ("d,0,s,true,1", "E10")]:
            self.src.write_text(prefix.replace("task {", "task {"+extra)+"copyrows("+call+");return change();}}")
            p = run(self.work, ROOT/"kern", "--json", "check", self.src, "--io", status=1)
            self.assertEqual(json.loads(p.stderr)["code"], code, call)
        for loan in ("borrow a=d {number(1,a[0].a);change();}",
                     "borrow var b=s {b[0].a=1;change();}"):
            self.src.write_text(prefix+loan+"return 0;}}")
            p = run(self.work, ROOT/"kern", "--json", "check", self.src, "--io", status=1)
            self.assertEqual(json.loads(p.stderr)["code"], "E98", loan)
        for call in ["d,3,s,0,1", "d,0,s,4,2", "d,4,s,0,0", "d,0,s,6,0",
                     "d,-1,s,0,0", "d,0,s,-1,1", "d,0,s,0,-1",
                     "d,1152921504606846976,s,0,0", "d,0,s,1152921504606846976,0",
                     "d,0,s,0,1152921504606846976"]:
            self.src.write_text(prefix+"copyrows("+call+");return change();}}")
            for arch in TARGETS:
                for flags in ((), ("--opt",)):
                    self.execute(self.compile(arch, "--io", *flags), status=2)

    def test_loan_and_type_boundaries(self):
        prefix = """layout R { x:i8, y:u64 }
          task { buf data:R[2];
            proc store(){data[1].x=1;return 0;}
            proc via(){return store();}
            proc main(){"""
        for arch in TARGETS:
            for body, code in [
                    ("borrow s=data {number(1,s[0].x);via();}", "E98"),
                    ("borrow var m=data {m[1].x=1; number(1,data[0].x);}", "E96"),
                    ("borrow s=data {borrow var m=s {m[0].x=2;}}", "E97"),
                    ("borrow s=data {number(1,s[0].x);} number(1,s[0].x);", "E17"),
                    ("data[0].x=true;", "E12"), ("data[0].y=-1;", "E12"),
                    ("data[1].x=1u;", "E12"), ("data[0].x=1;store64(data,0,0u);", "E74"),
                    ("borrow s=data {copyrows(s,0,data,0,1);}", "E97"),
                    ("borrow s=data {copyrows(data,0,s,0,1);}", "E96"),
                    ("borrow var s=data {copyrows(s,0,data,0,1);}", "E96"),
                    ("copybytes(data,0,data,0,1);", "E74"),
                    ("number(1,arg(0,data));", "E74"), ("number(1,open(data,1));", "E74"),
                    ("number(1,data[0]);", "E02"), ("data[0]=data[1];", "E02"),
                    ("number(1,data[0].x.y);", "E27"), ("number(1,data[0u].x);", "E10"),
                    ("borrow s=data {number(1,read(0,s,0,16));}", "E97")]:
                with self.subTest(arch=arch, body=body):
                    self.src.write_text(prefix+body+"return via();}}")
                    self.exe.write_bytes(b"prior")
                    p = run(self.work, ROOT/"kern-cross", "--json", "build", self.src, "--io",
                            "--target", arch, "-o", self.exe, status=1)
                    self.assertEqual(json.loads(p.stderr)["code"], code)
                    self.assertEqual(self.exe.read_bytes(), b"prior")
        for decl, code in [("layout X {}", "E26"), ("layout X {x:X}", "E26"),
                           ("layout X {x:Y} layout Y {p:i8}", "E26"),
                           ("layout X {x:bool}", "E26"), ("layout X {x:f64}", "E26"),
                           ("layout X {x:i8} enum X {A}", "E15"),
                           ("enum X {A} layout X {x:i8}", "E15"),
                           ("layout X {x:i8} layout X {y:u8}", "E15")]:
            self.src.write_text(decl+" fn main()=0")
            result = run(self.work, ROOT/"kern", "--json", "check", self.src, status=1)
            self.assertEqual(json.loads(result.stderr)["code"], code)

    def test_lean(self):
        deps = {"propext, Classical.choice, Quot.sound": "padding mask separate bounded",
                "propext, Quot.sound": "least embed product", "propext": "aligned"}
        expected = {n: axioms for axioms, names in deps.items() for n in names.split()}
        model = (ROOT/"proofs/Layouts.lean").read_text()
        self.assertCountEqual(re.findall(r"^theorem (\w+)", model, re.M), expected)
        checks = []
        for tool in ("kern", "kern-cross"):
            _, actual = load_region(ROOT/tool, ["layout_pad"], 16)
            checks.append(f"example : Layouts.routine = {list(actual)} := by rfl")
            for index in range(len(actual)):
                altered = bytearray(actual)
                altered[index] ^= 1
                checks.append(f"example : Layouts.routine ≠ {list(altered)} := by decide")
        checks.extend("#print axioms Layouts."+name for name in expected)
        (self.work/"Check.lean").write_text(model+"\n".join(checks)+"\n")
        lean = Path(shutil.which("lean")).resolve()
        lines = run(self.work, lean, "-j1", "-DwarningAsError=true", "-o",
                    "Check.olean", "Check.lean").stdout.decode().splitlines()
        replay = run(self.work, lean.with_name("leanchecker"), "-v", "Check")
        self.assertIn(b"replaying Check", replay.stdout+replay.stderr)
        for name, axioms in expected.items():
            self.assertIn(f"'Layouts.{name}' depends on axioms: [{axioms}]", lines)

    def test_limits(self):
        full = "layout R {"+",".join(f"x{i}:u8" for i in range(64))+"}"
        nested = "".join(f"layout X{i} {{v:{'u8' if not i else 'X'+str(i-1)}}}" for i in range(256))
        doubled = "layout D0 {x:u8}"+"".join(f"layout D{i+1} {{a:D{i},b:D{i}}}" for i in range(29))
        for layout, expr, expected, extra in [
                (full, "R.size", 64, full[:-1]+",x64:i8}"),
                (nested, "X255.offset("+"v."*255+"v)", 0, nested+full),
                (doubled, "D29.size", 2**29, doubled+"layout Overflow {x:D29,y:i8}")]:
            self.src.write_text(layout+" fn main()="+expr)
            for arch in TARGETS:
                self.execute(self.compile(arch), out=f"{expected}\n".encode())
                self.src.write_text(extra+" fn main()=0")
                run(self.work, ROOT/"kern-cross", "check", self.src, "--target", arch, status=1)
                self.src.write_text(layout+" fn main()="+expr)


if __name__ == "__main__":
    unittest.main()
