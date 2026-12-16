"""Check loop register encodings, frame equivalence, overflow and the arithmetic model."""
from itertools import product
from pathlib import Path
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LOW, HIGH = -(1 << 63), (1 << 63)-1
TRAP = b"kern: task failed (I/O, range or overflow)\n"
REG = (8, 9, 10, 11, 7, 6)
FRAME = ROOT/"build/kern-frame"


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def replay(work):
    lean = Path(shutil.which("lean")).resolve()
    source = (ROOT/"proofs/LoopRegisters.lean").read_text()
    names = re.findall(r"^theorem (\w+)", source, re.M)
    require(names == ["checkedAdd", "checkedSub", "fits", "countUp", "countDown",
                      "negatedCount", "lower", "upper", "writeThrough", "directCount", "conditionalNegate"], names)
    audit = "".join(f"#print axioms LoopRegisters.{name}\n" for name in names)
    (work/"LoopRegisters.lean").write_text(source + audit)
    opts = dict(cwd=work, env=dict(os.environ, LEAN_PATH=str(work)), text=True, timeout=60)
    log = subprocess.check_output([lean, "-t0", "-j1", "-DwarningAsError=true", "-o",
                                   "LoopRegisters.olean", "LoopRegisters.lean"], **opts)
    for name in names:
        axioms = re.findall(r"^'LoopRegisters\."+name+r"' depends on axioms: \[([^]]*)\]$", log, re.M)
        expected = {"propext"} if name == "writeThrough" else {"propext", "Classical.choice", "Quot.sound"}
        require(len(axioms) == 1 and set(axioms[0].split(", ")) == expected, (name, axioms))
    log = subprocess.check_output([lean.with_name("leanchecker"), "-v", "LoopRegisters"],
                                  stderr=subprocess.STDOUT, **opts)
    require("replaying LoopRegisters" in log, "no kernel replay")
    print(len(names), "loop theorems replayed")


def compile_pair(work, arch, source, profiles=False):
    path = work/"program.kn"
    path.write_text(source)
    outputs, traces = [], []
    compiler = ROOT/("kern" if arch == "x86_64" else "kern-cross")
    tools = [(compiler, []), (FRAME, [])]
    if profiles:
        tools.append((compiler, ["--opt"]))
    for tool, flags in tools:
        dest = work/("optimized" if flags else tool.name)
        args = [tool, "build", path, "--io", *flags, "--no-solver", "--target", arch, "-o"]
        subprocess.run([*args, dest, "--map"], timeout=10, check=True)
        subprocess.run([*args, work/"plain"], timeout=10, check=True)
        require(dest.read_bytes() == (work/"plain").read_bytes(), "map changed code")
        rows = list(struct.iter_unpack("<QQ", dest.with_suffix(".kmap").read_bytes()[48:-8]))
        require(all(a < b for (a,_),(b,_) in zip(rows,rows[1:])), "map order")
        traces.append([line for _,line in rows])
        outputs.append(dest)
    require(all(t == traces[0] for t in traces), "changed source rows")
    return outputs


def execute(images, runner, expected, data=b""):
    for executable in images:
        result = subprocess.run([*runner, executable], input=data, capture_output=True, timeout=15)
        want = (2, b"", TRAP) if expected is None else (0, expected, b"")
        got = (result.returncode, result.stdout, result.stderr)
        require(got == want, (executable, got[0], got[1][:80], got[2][:80], data[:32]))


def step(arch, i, j, down):
    if arch == "aarch64":
        if i == j:
            return struct.pack("<II", (0xeb000000 if down else 0xab000000) | (9+i)<<5, 0x54000047)
        return struct.pack("<II", (0xd1000401 if down else 0x91000401) | (9+i)<<5,
                           0x9a810000 | (9+j)<<5)
    reg = REG[j]
    rex = 0x49 if reg >= 8 else 0x48
    if i == j:
        return (b"\x48\xf7\xd8" if down else b"") + bytes([rex+3*(reg>=8), 1, 0xc0+8*(reg%8), 15, 128])
    return bytes([72, 141, 64, 255 if down else 1, rex, 15, 78 if down else 77, 192+reg%8])


def programs(arch):
    rng = random.Random(930217)
    edges = [LOW, LOW+1, -1, 0, 1, HIGH-1, HIGH]
    for down in (False, True):
        sign, cmp, delta = ("-", ">", -1) if down else ("+", "<", 1)
        for i, j in product(range(6), repeat=2):
            cases = list(product(edges, repeat=2))
            cases += [(rng.randint(LOW, HIGH), rng.randint(LOW, HIGH)) for _ in range(5)]
            names = [f"v{index}" for index in range(6)]
            declarations = [f"var {v}={'x' if k == i else 'y' if k == j else k+1};"
                            for k,v in enumerate(names)]
            check = "".join(f"if {v}!={k+1} {{ return 42; }}" for k,v in enumerate(names) if k not in (i,j))
            guard = f"{names[i]}{cmp}{names[j]}" if i != j else "y!=0"
            proc = f"""proc sample(x,y) {{
              {' '.join(declarations)}
              var spill=0;
              while spill<1 {{
                if {guard} {{
                  {names[j]}=({names[i]}){sign}(1);
                }}
                {check}
                spill=spill+1;
              }}
              return {names[j]};
            }}"""
            calls, answers = [], []
            for x,y in cases:
                use = (y != 0) if i == j else (x > y if down else x < y)
                value = x+delta if use else x if i == j else y
                if LOW <= value <= HIGH:
                    calls.append(f"number(1,sample({x},{y})); byte(1,10);")
                    answers.append(f"{value}\n")
            source = "task {\n"+proc+"\nproc main() {\n"+"\n".join(calls)+"\nreturn 0; }\n}\n"
            yield source, "".join(answers).encode(), step(arch,i,j,down), (i,j,down)


def special_cases(work, arch, runner):
    for body, expected in [
        ("if y==0 { x=x+1; }", None), ("if y==0 { z=z-1; }", None),
        ("if x<=x { y=x+1; }", None), ("if z>=z { y=z-1; }", None),
        ("y=x; if x<=y { y=x+1; }", None), ("y=z; if z>=y { y=z-1; }", None),
        ("if y<x { y=x+1; }", None), ("if x>z { z=x+1; }", None),
        ("if 1/y==0 { x=x+1; }", None), ("if y!=0 && 1/y==0 { x=x+1; }", 0),
        ("if y!=0 || 1/y==0 { x=x+1; }", None), ("if !(y==0) { z=z-1; }", 0),
        ("if x<y { y=x+1; } else { y=y-1; }", -1),
        ("if z<y { y=z+1; y=y+1; }", LOW+2),
        ("if z<y { if x>y { y=x-1; } }", HIGH-1),
        ("if y==0 { y=(x+1)-1; }", None),
        ("if y==0 { y=y+(x+1); }", None),
        ("if y==0 { y=shr(x,62)+1; }", 2),
        ("if y==0 { y=bit(ushr(z,61),7)+1; }", 5),
        ("if y==0 { y=x+y; y=y+1; }", None),
        ("if y==0 { y=z-x; }", None),
        ("if y==0 { y=x/x+z/x; }", 0), ("if y==0 { y=z/ -1; }", None),
        ("if y==0 { y=x%3-z%3; }", 3),
        ("if y==0 || 1/y==0 { y=y+1; }", 1),
        ("if y==0 && z<x { y=y-1; }", -1),
        ("if z<x { y=y+1; if x>z { y=y-1; } }", 0),
    ]:
        source = f"""task {{
          proc f() {{
            var x={HIGH}; var y=0; var z={LOW}; var k=0;
            while k<1 {{ {body} k=k+1; }}
            if x==z {{ return -5; }}
            return y;
          }}
          proc main() {{ number(1,f()); return 0; }}
        }}\n"""
        pair = compile_pair(work, arch, source, profiles=True)
        execute(pair, runner, None if expected is None else str(expected).encode())
    for effect in ("x=shl(x,1);", "byte(1,x);", "try close(x) else { return 9; }", "x=f(x);"):
        helper = "proc f(n) { return n+1; }" if "f(" in effect else ""
        source = f"""task {{ {helper}
          proc main() {{
            var x=0;
            while x<1 {{ x=x+1; if x==4 {{ {effect} }} }}
            return x-1;
          }}
        }}\n"""
        pair = compile_pair(work, arch, source)
        promoted = pair[0].read_bytes() != pair[1].read_bytes()
        require(promoted == bool(helper), ("incorrect direct call classification", effect))
        execute(pair, runner, b"")


def guarded_updates(work):
    from checked_choice import REGISTERS

    def program(dst, condition, body, args):
        decl = "".join(f"var v{i}=p{i};" for i in range(10))
        params = ",".join(f"p{i}" for i in range(10))
        intact = "".join(f"if v{i}!=p{i} {{return 41;}}" for i in range(10) if i != dst)
        calls = "".join("say(f("+",".join(map(str, row))+"));" for row in args)
        return f"""task {{
          buf data[2];
          proc f({params}) {{
            {decl}
            while p9!=42 {{
              if {condition} {{
                {body}
              }}
              {intact}
              return v{dst};
            }}
            return 0;
          }}
          proc main() {{ {calls} return data[0]; }}
        }}"""

    ops = (("==", 4), ("!=", 5), ("<", 12), ("<=", 14), (">", 15), (">=", 13))
    for i, left in enumerate(REGISTERS):
        for j, right in enumerate(REGISTERS):
            dst = (i+j) % 6
            reg = REG[dst]
            op, cc = ops[(i*3+j) % len(ops)]
            rows, expected = [], []
            for a, b in ((-9, 7), (7, -9), (0, 0)):
                row = list(range(10))
                row[i], row[j] = a, b
                rows.append(row)
                x, y = row[i], row[j]
                take = {4: x == y, 5: x != y, 12: x < y, 14: x <= y, 15: x > y, 13: x >= y}[cc]
                expected.append(-row[dst] if take else row[dst])
            text = program(dst, f"v{i}{op}v{j}", f"v{dst}=-v{dst};", rows)
            images = compile_pair(work, "x86_64", text, profiles=True)
            execute(images, [], "".join(f"{n}\n" for n in expected).encode())
            rex = 0x48 + left//8 + 4*(right//8)
            cmp = bytes([0x31, 0xc0, rex, 0x39, 0xc0+left%8+8*(right%8), 15, 0x90+cc, 0xc0])
            mask = bytes([0x48, 0xf7, 0xd8, 0x48+reg//8, 0x31, 0xc0+reg%8,
                          0x48+reg//8, 0x29, 0xc0+reg%8, 15, 128])
            require(cmp+mask in images[-1].read_bytes(), (i, j, op))

    for guard, body, value, expected in (
        ("v1==34", "v0=-v0;", LOW, LOW),
        ("v1!=34", "v0=-v0;", LOW, None),
        ("v1<127", "v0=-v0;", HIGH, -HIGH),
        ("v1>=-128", "v0=-v1;", LOW, -1),
        ("v1==1", "v0+=1;", HIGH, None),
        ("v1==1", "v0-=1;", LOW, None),
        ("v1==1", "v0=-v0; v0+=1;", 2, -1),
        ("v1==1", "v0=-v0;", 0, 0),
        ("data[v1]==0", "v0=-v0;", 1, -1),
        ("data[v0]==0", "v0=-v0;", 2, None),
        ("v1==1 || data[v0]==0", "v0=-v0;", 2, -2),
        ("v1!=1 && data[v0]==0", "v0=-v0;", LOW, LOW),
    ):
        text = program(0, guard, body, [[value, *range(1, 10)]])
        for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
            images = compile_pair(work, arch, text, profiles=True)
            execute(images, runner, None if expected is None else f"{expected}\n".encode())


def frame_steps(work):
    def program(dst, guard, body, calls):
        decl = "".join(f"var v{i}={'y' if i == dst else i};" for i in range(10))
        keep = "".join(f"if v{i}!={i} {{return 41;}}" for i in range(10) if i != dst)
        runs = "".join(f"say(f({a},{b}));" for a, b in calls)
        return f"""task {{
          proc f(x,y) {{
            {decl}
            var saved=x;
            var other=y;
            var i=0;
            while i<1 {{
              if {guard} {{
                {body}
              }}
              {keep}
              if saved!=x {{return 42;}}
              if other!=y {{return 43;}}
              i+=1;
            }}
            return v{dst};
          }}
          proc main() {{ {runs} return 0; }}
        }}"""

    edges = (LOW, LOW+1, -1, 0, 1, HIGH-1, HIGH)
    cases = list(product(edges, repeat=2))
    for dst, down in product(range(6), (False, True)):
        op, sign = (">", "-") if down else ("<", "+")
        source = program(dst, f"saved{op}v{dst}", f"v{dst}=saved{sign}1;", cases)
        images = compile_pair(work, "x86_64", source, profiles=True)
        values = [max(x-1, y) if down else min(x+1, y) for x, y in cases]
        execute(images, [], "".join(f"{v}\n" for v in values).encode())
        move = step("x86_64", 10, dst, down)
        data = images[-1].read_bytes()
        require(data.count(move) == 1, (dst, down, "frame step"))
        rows = struct.iter_unpack("<QQ", images[-1].with_suffix(".kmap").read_bytes()[48:-8])
        line = next(i for i, s in enumerate(source.splitlines(), 1) if f"v{dst}=saved" in s)
        require((data.index(move), line) in rows, (dst, down, "source row"))

    for guard, body, x, y, expected in (
        ("saved<=v0", "v0=saved+1;", HIGH, HIGH, None),
        ("saved>=v0", "v0=saved-1;", LOW, LOW, None),
        ("saved<v0", "v0=saved-1;", LOW, 0, None),
        ("saved>v0", "v0=saved+1;", HIGH, 0, None),
        ("saved<v0", "v0=other+1;", 0, HIGH, None),
        ("saved<v1", "v0=saved+1;", 0, -7, 1),
        ("saved<v0", "v0=saved+2;", HIGH-1, HIGH, None),
        ("saved<v0", "v0=saved+1; v0+=1;", 2, 8, 4),
        ("saved<v0 && other<0", "v0=saved+1;", 2, 8, 8),
    ):
        images = compile_pair(work, "x86_64", program(0, guard, body, [(x, y)]), profiles=True)
        execute(images, [], None if expected is None else f"{expected}\n".encode())


def main():
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        work = Path(tmp).resolve()
        replay(work)
        guarded_updates(work)
        frame_steps(work)
        for arch, runner in [("x86_64", []), ("aarch64", ["qemu-aarch64-static"])]:
            tests = 0
            for source, answer, code, description in programs(arch):
                i, j, down = description
                direct = arch == "x86_64" and i == j
                pair = compile_pair(work, arch, source, profiles=direct)
                if direct:
                    reg = REG[j]
                    operation = bytes([0x49 if reg >= 8 else 0x48, 0x29 if down else 1,
                                       0xc0 + reg%8, 0x0f, 0x80])
                    image = pair[-1].read_bytes()
                    require(b"\x0f\xb6\xc0" + operation in image, (description, operation.hex()))
                require(code in pair[0].read_bytes() and code not in pair[1].read_bytes(),
                        (arch, description, code.hex()))
                execute(pair, runner, answer)
                tests += answer.count(b"\n")
            special_cases(work, arch, runner)
            print(arch, tests, "exact outputs plus branch, rejection and lifetime checks")


if __name__ == "__main__":
    main()
