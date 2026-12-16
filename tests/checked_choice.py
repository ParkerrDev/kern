"""Guarded register assignments may reuse only complete checked expressions."""
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest


def task(lhs, op, rhs, pad=0, body="v = EXPR;", x=3, v=4):
    locals_ = "".join(f"var k{i} = {i};" for i in range(pad))
    total = "".join(f" + k{i}" for i in range(pad))
    return f"""task {{
  words a[8];
  words b[8];
  proc f(n) {{
    {locals_}
    var v = {v};
    var x = {x};
    var j = 0;
    while j < n {{
      a[2] = 2;
      b[2] = 6;
      if {lhs} {op} v {{
        {body.replace("EXPR", rhs)}
      }}
      j = j+1;
    }}
    return v{total}+a[2]+b[2]+x-x;
  }}
  proc main() {{
    byte(1,65);
    number(1,f(2));
    return 0;
  }}
}}"""


class ByteEquality(unittest.TestCase):
    def test_signed_left_and_guard(self):
        from itertools import product
        from loop_registers import LOW, HIGH, compile_pair, execute

        for slot, reg in enumerate(REGISTERS):
            pad = "".join(f"var z{k}=0;" for k in range(slot))
            tail = "".join(f"+z{k}" for k in range(slot))
            for op in ("==", "!="):
                src = f"""task {{
                  buf a[4];
                  proc sample(n,value) {{
                    {pad}
                    var j=n;
                    var k=0;
                    a[0]=255;
                    while k<1 {{
                      if value {op} a[j] {{return 3{tail};}}
                      k+=1;
                    }}
                    return 4{tail};
                  }}
                  proc main() {{ RUN return 0; }}
                }}"""
                rows = list(product((0, 3), (LOW, -1, 0, 1, 255, 256, HIGH)))
                calls = "".join(f"say(sample({i},{v}));" for i, v in rows)
                want = "".join("3\n" if (v == (255 if i == 0 else 0)) == (op == "==")
                               else "4\n" for i, v in rows)
                with self.subTest(slot=slot, op=op), tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp)
                    images = compile_pair(work, "x86_64", src.replace("RUN", calls), True)
                    execute(images, [], want.encode())
                    load = bytes((0x41+2*(reg//8), 15, 182, 140, 7+8*(reg%8)))
                    guard = bytes((0x48+reg//8, 0x81, 0xf8+reg%8, 4, 0, 0, 0, 15, 0x83))
                    code = images[-1].read_bytes()
                    self.assertEqual(code.count(load), 1)
                    offset = code.index(load)
                    self.assertEqual(code[offset-13:offset-4], guard)
                    for bad in (-1, 4, HIGH):
                        text = src.replace("RUN", f"say(sample({bad},1));")
                        execute(compile_pair(work, "x86_64", text, True), [], None)

    def test_effect_order(self):
        from loop_registers import compile_pair, execute

        for guard, result in (
            ("i==4 || a[0]==a[i]", b"1\n"),
            ("i!=4 && a[0]!=a[i]", b"0\n"),
            ("i==4 && a[0]==a[i]", None),
            ("a[0]==a[i] || i==4", None),
            ("a[0]==a[i]-1", None),
        ):
            src = f"""task {{
              buf a[4];
              proc f(n) {{
                var i=n;
                while i==4 {{
                  if {guard} {{ return 1; }}
                  return 0;
                }}
                return 2;
              }}
              proc main() {{ say(f(4)); return 0; }}
            }}"""
            with self.subTest(guard=guard), tempfile.TemporaryDirectory() as tmp:
                execute(compile_pair(Path(tmp), "x86_64", src, True), [], result)


class ExtendedIndex(unittest.TestCase):
    def test_live_offsets(self):
        from loop_registers import compile_pair, execute

        with tempfile.TemporaryDirectory() as tmp:
            for slot, reg in enumerate(REGISTERS, 1):
                with self.subTest(slot=slot):
                    source = self.source(slot, 16, "b[j]=3; w[16]=b[j]*(j-127)+2*(j+127);")
                    images = compile_pair(Path(tmp), "x86_64", source, True)
                    execute(images, [], b"-44\n")
                    prefix = bytes([0x48+reg//8, 0x8d, 0x48+reg%8])
                    if reg == 12:
                        prefix += b"\x24"
                    for offset in (-127, 127):
                        code = prefix + bytes([offset % 256])
                        self.assertEqual([p.read_bytes().count(code) for p in images], [0, 0, 1])

    def test_offset_guards(self):
        from loop_registers import HIGH, LOW, compile_pair, execute

        for body, expected in (
            ("w[j]=2; w[16]=w[j]/(j-16);", None),
            (f"w[j]=2; w[16]={HIGH}+(j-15);", None),
            (f"w[j]=2; j={HIGH}; w[16]=2/(j+1);", None),
            (f"w[j]=2; if j>0 {{j={LOW};}} w[16]=2/(j-1);", None),
            ("w[j]=2; w[16]=w[j]*(j-(-128));", b"288\n"),
            ("w[j]=2; if w[j]<(j-1) {w[16]=9;}", b"9\n"),
            ("w[j]=2; w[16]=w[j]-(j+127);", b"-141\n"),
        ):
            for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
                with self.subTest(body=body, arch=arch), tempfile.TemporaryDirectory() as tmp:
                    images = compile_pair(Path(tmp), arch, self.source(1, 16, body), True)
                    execute(images, runner, expected)

    def source(self, slot, index, body):
        pad = "".join(f"var k{i}=0;" for i in range(slot-1))
        suffix = "".join(f"+k{i}" for i in range(slot-1))
        effect = "proc effect() { byte(1,65); return 9; }" if "effect()" in body else ""
        return f"""task {{
          words w[17]; words u:u64[17]; buf b[17]; buf narrow[16];
          {effect}
          proc f(n) {{
            {pad}
            var j=n;
            var i=0;
            while i<1 {{
              {body}
              i+=1;
            }}
            return w[16]+b[16]+i64(u[16])+narrow[0]{suffix};
          }}
          proc main() {{ say(f({index})); return 0; }}
        }}"""

    def test_encodings(self):
        from loop_registers import compile_pair, execute

        for slot, reg in enumerate((3, 12, 13, 14), 7):
            with self.subTest(slot=slot), tempfile.TemporaryDirectory() as tmp:
                src = self.source(slot, 16, """
                  w[j]=7; b[j]=w[j]+2; u[j]=16u;
                  u[j]=bor(1u,u[j]); w[j]=w[j]+b[j];
                """)
                images = compile_pair(Path(tmp), "x86_64", src, profiles=True)
                execute(images, [], b"42\n")
                high, low = divmod(reg, 8)
                guard = bytes((0x48+high, 0x81, 0xf8+low, 17, 0, 0, 0, 15, 0x83))
                self.assertEqual([p.read_bytes().count(guard) for p in images], [0, 0, 1])
                data = images[-1].read_bytes()
                self.assertIn(bytes((0x49+2*high, 0xc7, 0x84, 0xc7+8*low)), data)
                self.assertIn(bytes((0x41+2*high, 0x88, 0x84, 7+8*low)), data)
                self.assertIn(bytes((0x49+2*high, 0x0b, 0x84, 0xc7+8*low)), data)

    def test_call_and_recycling(self):
        from loop_registers import compile_pair, execute

        for slot in range(7, 11):
            with self.subTest(slot=slot), tempfile.TemporaryDirectory() as tmp:
                call = self.source(slot, 16, "w[j]=effect(); b[j]=w[j];")
                images = compile_pair(Path(tmp), "x86_64", call, profiles=True)
                execute(images, [], b"A18\n")
                # The first ten slots are occupied. Only j retires before
                # the initializer for replacement, which must lose j's bound.
                names = [f"k{i}" if i+1 != slot else "j" for i in range(10)]
                decl = "".join(f"var {name}=0;" for name in names)
                keep = "".join(f"+{name}" for name in names if name != "j")
                source = f"""task {{
                  words w[17];
                  proc f(n) {{
                    while n>0 {{
                      {decl}
                      w[j]=17;
                      let replacement=w[j];
                      return w[replacement]{keep};
                    }}
                    return 0;
                  }}
                  proc main() {{ say(f(1)); return 0; }}
                }}"""
                images = compile_pair(Path(tmp), "x86_64", source, profiles=True)
                execute(images, [], None)
                reg = (3, 12, 13, 14)[slot-7]
                guard = bytes((0x48+reg//8, 0x81, 0xf8+reg%8, 17, 0, 0, 0, 15, 0x83))
                self.assertEqual(images[-1].read_bytes().count(guard), 2)

    def test_lifetime(self):
        from loop_registers import TRAP, compile_pair

        for slot in range(7, 11):
            for index, body, stdout in (
                (16, "w[j]=1; j+=1; b[j]=1;", b""),
                (16, "w[j]=1; narrow[j]=1;", b""),
                (16, "w[j]=1; if n>0 { j=17; } b[j]=1;", b""),
                (16, "w[j]=1; if n>0 { j=17; } else { j=0; } w[j]=2;", b""),
                (16, "w[j]=1; while j<18 { b[j]=1; j+=1; }", b""),
                (16, "w[j]=1; w[j+1]=2;", b""),
                (16, "w[j]=1; b[j]=256;", b""),
                (-1, "w[j]=effect();", b"A"),
                (17, "w[j]=w[j]+effect();", b""),
                (17, "if n<0 { w[j]=1; } w[j]=effect();", b"A"),
            ):
                with self.subTest(slot=slot, body=body), tempfile.TemporaryDirectory() as tmp:
                    src = self.source(slot, index, body)
                    for exe in compile_pair(Path(tmp), "x86_64", src, profiles=True):
                        p = subprocess.run([exe], capture_output=True, timeout=5)
                        self.assertEqual((p.returncode, p.stdout, p.stderr), (2, stdout, TRAP))


class IndexPair(unittest.TestCase):
    def test_encodings(self):
        from loop_registers import REG, compile_pair, execute

        slots = "".join(f"var a{i}={i};" for i in range(6))
        for x in range(6):
            for y in range(6):
                source = f"""task {{
                  words w[16]; buf b[16];
                  proc f(n) {{
                    {slots}
                    var i=0;
                    while i<n {{
                      let z=w[a{y}];
                      if b[a{x}+a{y}]==z {{ i+=1; }} else {{ return 1; }}
                    }}
                    return a0+a1+a2+a3+a4+a5;
                  }}
                  proc main() {{ say(f(1)); return 0; }}
                }}"""
                rex = 0x48 + (x < 4) + 2*(y < 4)
                sib = (REG[y] & 7)*8 + (REG[x] & 7)
                guard = bytes((rex, 0x8d, 4, sib)) + b"\x48\x3d\x10\0\0\0\x0f\x83"
                with self.subTest(x=x, y=y), tempfile.TemporaryDirectory() as tmp:
                    images = compile_pair(Path(tmp), "x86_64", source, profiles=True)
                    execute(images, [], b"15\n")
                    self.assertEqual([exe.read_bytes().count(guard) for exe in images], [0, 0, 1])

    def test_bound_lifetime(self):
        from loop_registers import LOW, HIGH, TRAP, compile_pair

        for x, y, body, expected in (
            (-7, 7, "let z=w[y]; return w[x+y]+z;", b"42\n"),
            (7, -7, "let z=w[x]; return w[x+y]+z;", b"42\n"),
            (-8, 7, "let z=w[y]; return w[x+y]+z;", None),
            (HIGH, 1, "let z=w[y]; return w[x+y]+z;", None),
            (LOW, 0, "let z=w[y]; return w[x+y]+z;", None),
            (LOW, LOW, "return w[x+y];", None),
            (0, LOW, f"let z=w[x]; x={LOW}; return w[x+y]+z;", None),
            (0, LOW, f"let z=w[x]; if y<0 {{ x={LOW}; }} return w[x+y]+z;", None),
            (0, 0, f"""let z=w[x]; while w[x+y]==42 {{
                          if x<0 {{ return 1; }} x={LOW}; y={LOW};
                        }} return z;""", None),
            (HIGH, 1, "let z=w[y]; w[x+y]=effect(); return z;", None),
            (-8, 7, "let z=w[y]; w[x+y]=effect(); return z;", b"A"),
        ):
            source = f"""task {{
              words w[8];
              {"proc effect() { byte(1,65); return 0; }" if "effect()" in body else ""}
              proc f(a,b) {{
                var x=a; var y=b; var i=0;
                while i<1 {{ {body} }}
                return 0;
              }}
              proc main() {{ w[0]=42; say(f({x},{y})); return 0; }}
            }}"""
            with self.subTest(body=body, x=x, y=y), tempfile.TemporaryDirectory() as tmp:
                for exe in compile_pair(Path(tmp), "x86_64", source, profiles=True):
                    p = subprocess.run([exe], capture_output=True, timeout=3)
                    want = (0, expected, b"") if expected == b"42\n" else (2, expected or b"", TRAP)
                    self.assertEqual((p.returncode, p.stdout, p.stderr), want)


class CheckedChoice(unittest.TestCase):
    def compare(self, source, folded, trap=False):
        with tempfile.TemporaryDirectory(dir="build") as tmp:
            path = Path(tmp) / "choice.kn"
            path.write_text(source)
            exe = path.with_suffix("")
            for opt in (False, True):
                cmd = ["./metal", "build", path, "--io", "-o", exe]
                if opt:
                    cmd.append("--opt")
                subprocess.run(cmd, check=True, timeout=10)
                image = exe.read_bytes()
                subprocess.run([*cmd, "--map"], check=True, timeout=10)
                self.assertEqual(image, exe.read_bytes())
                instructions = re.findall(rb"[\x48\x49\x4c\x4d]\x0f[\x4c-\x4f][\xc0-\xff]", image)
                self.assertEqual(len(instructions), int(folded and opt), source)
                p = subprocess.run([exe], capture_output=True, timeout=5)
                result = p.returncode, p.stdout, p.stderr
                if not opt:
                    self.assertEqual(p.returncode > 0, trap)
                    self.assertGreaterEqual(p.returncode, 0)
                    if trap:
                        self.assertEqual(p.stdout, b"A")
                    reference = result
                else:
                    self.assertEqual(reference, result, source)

    def test_registers_and_order(self):
        for pad in range(9):
            for op in ("<", "<=", ">", ">="):
                for lhs in ("x", "x+1", "a[x-1]+1"):
                    with self.subTest(pad=pad, op=op, lhs=lhs):
                        self.compare(task(lhs, op, lhs, pad), True)

    def test_register_pairs(self):
        from loop_registers import HIGH, LOW, compile_pair, execute

        with tempfile.TemporaryDirectory() as folder:
            for s, src in enumerate(REGISTERS):
                for d, dst in enumerate(REGISTERS):
                    op = ("<", "<=", ">", ">=")[(s+3*d) % 4]
                    initial = [str(i) for i in range(10)]
                    initial[d] = "b"
                    initial[s] = "a"
                    decl = "".join(f"var v{i}={v};" for i,v in enumerate(initial))
                    intact = "".join(f"if v{i}!={v} {{return 7;}}"
                                     for i,v in enumerate(initial) if i != d)
                    program = f"""task {{
                      proc f(a,b) {{
                        {decl}
                        while b!=7 {{
                          if v{s} {op} v{d} {{
                            v{d}=v{s};
                          }}
                          {intact}
                          return v{d};
                        }}
                        return 7;
                      }}
                      proc main(){{say(f({LOW},{HIGH}));say(f({HIGH},{LOW}));
                        say(f(-1,-1));return 0;}}
                    }}"""
                    images = compile_pair(Path(folder), "x86_64", program, True)
                    rex = 0x48 + 4*(dst//8) + src//8
                    modrm = 0xc0 + 8*(dst%8) + src%8
                    pair = bytes([rex, 0x39, modrm, rex, 15, 0x40+CODES[op], modrm])
                    offset = images[-1].read_bytes().index(pair)
                    rows = dict(struct.iter_unpack("<QQ", images[-1].with_suffix(
                        ".kmap").read_bytes()[48:-8]))
                    self.assertEqual((rows[offset], rows[offset+3]), (5,6))
                    pick = min if op.startswith("<") else max
                    first, second = (LOW, HIGH) if s == d else (pick(LOW,HIGH),)*2
                    execute(images, [], f"{first}\n{second}\n-1\n".encode())

    def test_mismatch(self):
        for rhs in ("b[x-1]+1", "a[x-2]+1", "a[x-1]+2", "a[x-1]-1", "a[v-1]+1"):
            self.compare(task("a[x-1]+1", "<", rhs), False)
        for body in ("a[2]=6; v=EXPR;", "x=x+1; v=EXPR;", "v=EXPR; v=v+1;"):
            self.compare(task("a[x-1]+1", "<", "a[x-1]+1", body=body), False)
        self.compare(task("x+1", "<", "x+1", pad=10), False)

    def test_replay(self):
        from call_registers import replay_model

        with tempfile.TemporaryDirectory() as folder:
            replay_model(Path(folder), "CheckedChoice", {
                "": "byteOperand",
                "propext": "reuse",
                "propext, Classical.choice, Quot.sound": "lower upper offsetGuard pairGuard guardedRead checkedRead pairRead entryBound indexSource widerRead compareFields liveOffset byteTrap",
                "propext, Quot.sound": "indexEncoding",
            })

    def test_entry_bounds(self):
        from loop_registers import compile_pair, execute

        for body, tail, expected, guards in (
            ("if x > 0 { v += 1; }", "a[x] = v;", b"1\n", 1),
            ("if x > 0 { v = x * 2; }", "a[x] = v;", b"14\n", 1),
            ("if x < 0 { v = a[x]; }", "a[x] = v;", b"0\n", 2),
            ("if x > 0 { x += 1; }", "a[x] = v;", None, 2),
            ("if x > 0 { x = 8; v += 1; }", "a[x] = v;", None, 2),
            ("if x < 0 { v = x; } else { x = 8; }", "a[x] = v;", None, 2),
            ("if x > 0 { if x > 2 { x += 1; } }", "a[x] = v;", None, 2),
            ("if x > 0 { v += 1; }", "b[x] = v;", None, 1),
        ):
            source = f"""task {{
              words a[8];
              words b[7];
              proc f(n) {{
                var k = 0;
                var result = 0;
                while k < 1 {{
                  var x = n;
                  var v = a[x];
                  {body}
                  {tail}
                  result = v+b[0]+a[0];
                  k += 1;
                }}
                return result;
              }}
              proc main() {{ say(f(7)); return 0; }}
            }}"""
            for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
                with self.subTest(arch=arch, body=body, tail=tail), tempfile.TemporaryDirectory() as tmp:
                    images = compile_pair(Path(tmp), arch, source, profiles=True)
                    execute(images, runner, expected)
                    if arch == "x86_64":
                        self.assertEqual(images[-1].read_bytes().count(b"\x49\x81\xfa\x08\0\0\0\x0f\x83"), guards)

    def test_offsets(self):
        from loop_registers import HIGH, LOW, compile_pair, execute

        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            for op in ("+", "-"):
                for k in (-129, -128, -1, 0, 1, 127, 128):
                    offset = k if op == "+" else -k
                    operands = (LOW, -1-offset, -offset, 7-offset, 8-offset, HIGH)
                    for x in operands:
                        text = f"""task {{
                          words a[8];
                          proc f(n) {{
                            var x=n;
                            while x==n {{ return a[x {op} {k}]; }}
                            return 0;
                          }}
                          proc main() {{
                            a[0]=11; a[7]=29;
                            number(1,f({x}));
                            return 0;
                          }}
                        }}"""
                        images = compile_pair(work, "x86_64", text, profiles=True)
                        execute(images, [], {0: b"11", 7: b"29"}.get(x+offset))
                        if -128 <= k <= 127:
                            modrm = 0xc0 if op == "+" else 0xe8
                            step = bytes((0x48, 0x83, modrm, k & 255))
                            self.assertIn(step + bytes.fromhex("483d080000000f83"),
                                          images[-1].read_bytes())

    def test_every_literal(self):
        from loop_registers import compile_pair, execute

        with tempfile.TemporaryDirectory() as folder:
            for kind in ("words", "buf"):
                for op, sign in (("+", 1), ("-", -1)):
                    steps = range(-128, 128)
                    body = "".join(f"byte(1,a[x {op} {k}]);" for k in steps)
                    text = f"""task {{
                      {kind} a[257];
                      proc f(x) {{ {body} return 0; }}
                      proc main() {{
                        var j=0;
                        while j<257 {{ a[j]=j%256; j+=1; }}
                        return f(128);
                      }}
                    }}"""
                    images = compile_pair(Path(folder), "x86_64", text, profiles=True)
                    expected = bytes((128+sign*k) % 256 for k in steps)
                    execute(images, [], expected)

    def test_computed_index(self):
        from loop_registers import HIGH, LOW, compile_pair, execute

        # A wrapped intermediate may alias a valid slot. Only the last
        # step may rely on the range guard. Include both buffer widths.
        with tempfile.TemporaryDirectory() as folder:
            for x, y, expression, answer in (
                (LOW, LOW, "x+y+2", None),
                (HIGH, HIGH, "x+y+4", None),
                (HIGH, 1, "x+y-1", None),
                (LOW, 0, "x+y-1", None),
                (HIGH, 0, "x+y+2", None),
                (-1, 4, "x+y-1", b"42"),
                (7, 0, "x-5+y", b"42"),
                (4, 3, "x+y-5", b"42"),
            ):
                for kind in ("buf", "words"):
                    text = f"""task {{
                      {kind} a[8];
                      proc f(n,m) {{
                        var x=n; var y=m;
                        while x==n {{ return a[{expression}]; }}
                        return 0;
                      }}
                      proc main() {{
                        a[2]=42; number(1,f({x},{y})); return 0;
                      }}
                    }}"""
                    images = compile_pair(Path(folder), "x86_64", text, profiles=True)
                    execute(images, [], answer)

    def test_effects(self):
        from loop_registers import HIGH, LOW, TRAP, compile_pair

        for stmt, x, output in (
            ("a[x+1]=mark();", HIGH, b""),
            ("a[x-1]=mark();", LOW, b""),
            ("a[x+1]=mark();", 7, b"B"),
            ("return a[(x+1)+mark()-1];", HIGH, b""),
            ("return a[mark()+x-1];", LOW, b"B"),
            ("return a[(x*2)+mark()+1];", LOW, b""),
        ):
            text = f"""task {{
              words a[8];
              proc mark() {{ byte(1,66); return 0; }}
              proc f(x) {{ {stmt} {"" if stmt.startswith("return") else "return a[0];"} }}
              proc main() {{ return f({x}); }}
            }}"""
            with tempfile.TemporaryDirectory() as folder:
                images = compile_pair(Path(folder), "x86_64", text, profiles=True)
                for exe in images:
                    p = subprocess.run([exe], capture_output=True, timeout=5)
                    self.assertEqual((p.returncode, p.stdout, p.stderr), (2, output, TRAP), stmt)

    def test_trap_order(self):
        for expr, x in (("a[x-1]+1", 0), ("a[x-1]+1", 9), ("x+1", 2**63-1)):
            self.compare(task(expr, "<", expr, x=x), True, True)
        self.compare(task("x+1", "<", "a[x-1]+1", x=0), False, True)
        self.compare(task("x+1", ">", "a[x-1]+1", x=0), False)


REGISTERS = (8, 9, 10, 11, 7, 6, 3, 12, 13, 14)
CODES = {"==": 4, "!=": 5, "<": 12, ">=": 13, "<=": 14, ">": 15}


def reset_program(slot, test, body="v = 0;", extra=""):
    pad = "".join(f"var k{i}={i};" for i in range(slot))
    uses = "".join(f"+k{i}" for i in range(slot))
    return f"""task {{
  {"words a[4];" if "a[" in test+body else ""}
  proc step(x) {{
    {pad}
    var v = -7;
    var i = 0;
    while i < 1 {{
      if {test} {{
        {body}
      }} {extra}
      i += 1;
    }}
    return v{uses};
  }}
  proc main() {{
    say(step(-1));
    say(step(0));
    say(step(1));
    return 0;
  }}
}}"""


class Reset(unittest.TestCase):
    def test_registers(self):
        from loop_registers import compile_pair, execute

        with tempfile.TemporaryDirectory() as folder:
            for slot, reg in enumerate(REGISTERS):
                for op, code in CODES.items():
                    images = compile_pair(Path(folder), "x86_64", reset_program(slot, "x "+op+" 0"), True)
                    pattern = bytes([0xb8, 0, 0, 0, 0, 0x4c if reg >= 8 else 0x48, 15,
                                     0x40+code, 0xc0+8*(reg % 8)])
                    self.assertIn(pattern, images[-1].read_bytes(), (slot, op))
                    for exe in images[:-1]:
                        self.assertNotIn(pattern, exe.read_bytes())
                    answers = []
                    for x in (-1, 0, 1):
                        yes = {"==": x == 0, "!=": x != 0, "<": x < 0, ">=": x >= 0,
                               "<=": x <= 0, ">": x > 0}[op]
                        answers.append(str(sum(range(slot)) + (0 if yes else -7)))
                    execute(images, [], ("\n".join(answers)+"\n").encode())

    def test_paths(self):
        from loop_registers import compile_pair, execute

        cases = [
            (reset_program(10, "x < 0"), b"45\n38\n38\n"),
            (reset_program(0, "x < 0", "v = 1;"), b"1\n-7\n-7\n"),
            (reset_program(0, "x < 0", "v = 0; v += 1;"), b"1\n-7\n-7\n"),
            (reset_program(0, "x < 0", extra="else { v = 3; }"), b"0\n3\n3\n"),
            (reset_program(0, "x >= 0 && a[x] == 0"), b"-7\n0\n0\n"),
            (reset_program(0, "x < 0", "v = a[x];"), None),
            (reset_program(0, "a[x] == 0"), None),
            (reset_program(0, "v < x"), b"0\n0\n0\n"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            for text, answer in cases:
                for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
                    images = compile_pair(Path(folder), arch, text, True)
                    execute(images, runner, answer)

    def test_model(self):
        from call_registers import replay_model

        with tempfile.TemporaryDirectory() as folder:
            replay_model(Path(folder), "GuardedReset", {
                "propext, Quot.sound": "equivalent",
                "": "first update suffix runs",
                "propext, Classical.choice, Quot.sound": "bounded",
            })


if __name__ == "__main__":
    unittest.main()
