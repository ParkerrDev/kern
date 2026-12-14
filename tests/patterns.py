"""Compare emitted branches to the closed-domain model on both Linux targets."""
from itertools import permutations
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EFFECTS = """enum Color { Red, Green, Blue }
fn choose(c:Color,x):Color = match x==0 { false:Color.Green, true:c }
task {
  var hits;
  proc hit(v) { hits=hits+1; return v; }
  proc main() {
    var c=Color.Blue;
    c=choose(Color.Red,hit(0));
    let result=match choose(c,hit(0)) {
      Blue: 1/0, Color.Red: match true {false:1/0,true:hit(25)}, Green:hit(23)
    };
    if c==Color.Red { number(1,result); }
    byte(1,32);
    number(1,hits);
    return 0;
  }
}
"""
SAFE = """enum Kind { Zero, Other }
fn classify(x):Kind ens (out==Kind.Zero)==(x==0) =
  if x==0 {Kind.Zero} else {Kind.Other}
fn checked(k:Kind) req k==Kind.Zero = 7
fn main(x) = {
  keep k=classify(x);
  match k {
    Zero:{prove x==0; checked(k)},
    Other:{prove k==Kind.Other; 100/x}
  }
}
def same(k:Kind):Kind = match k {Other:Kind.Other,Zero:Kind.Zero}
law identity(k:Kind) = same(k)==k
never empty(k:Kind) = k!=Kind.Zero && k!=Kind.Other
"""
ORDER = [(i*29+63) % 64 for i in range(64)]


def run(*args, status=0, **kw):
    result = subprocess.run(args, capture_output=True, timeout=30, **kw)
    if result.returncode != status:
        raise AssertionError((args, result.returncode, result.stderr[:400]))
    return result


def replay(work):
    lean = Path(shutil.which("lean")).resolve()
    source = (ROOT/"proofs/Patterns.lean").read_text()
    names = re.findall(r"^theorem (\w+)", source, re.M)
    if sorted(names) != ["correct", "exhaustive", "extension", "seen", "select", "unique"]:
        raise AssertionError(names)
    (work/"Patterns.lean").write_text(source + "".join(f"#print axioms Patterns.{n}\n" for n in names))
    options = dict(cwd=work, env=dict(os.environ, LEAN_PATH=str(work)))
    log = run(lean, "-t0", "-j1", "-DwarningAsError=true", "-o", "Patterns.olean",
              "Patterns.lean", **options).stdout.decode()
    for name in names:
        axioms = re.findall(r"^'Patterns\."+name+r"' depends on axioms: \[([^]]*)\]$", log, re.M)
        expected = {"propext"} if name == "select" else {"propext", "Classical.choice", "Quot.sound"}
        if len(axioms) != 1 or set(axioms[0].split(", ")) != expected:
            raise AssertionError((name, axioms))
    check = run(lean.with_name("leanchecker"), "-v", "Patterns", **options)
    if b"replaying Patterns" not in check.stdout + check.stderr:
        raise AssertionError("no kernel replay")
    print(len(names), "pattern theorems replayed")


def table(order):
    names = [f"V{i}" for i in range(len(order))]
    arms = [f"V{i}:{i+101}" for i in order]
    return ("enum K {" + ",".join(names) + "}\nfn at(x:K)=match x {" + ",".join(arms) + "}\n")


def native_chain(arch, order):
    # Reconstruct each immediate and both destinations without consulting
    # the emitter. Each failure skips one value and its exit branch.
    code = bytearray()
    for index, tag in enumerate(order[:-1]):
        remaining = len(order)-index-2
        if arch == "x86_64":
            code.extend(b"\x48\x83\xf8" + bytes([tag]) + b"\x0f\x85" + struct.pack("<i", 12))
            code.extend(b"\x48\xc7\xc0" + struct.pack("<i", tag+101))
            code.extend(b"\xe9" + struct.pack("<i", remaining*22+7))
        else:
            code.extend(struct.pack("<5I", 0xf100001f | tag << 10, 0x54000040, 0x14000003,
                                    0xd2800000 | (tag+101) << 5, 0x14000000 | (remaining*5+2)))
    last = order[-1]+101
    if arch == "x86_64":
        code.extend(b"\x48\xc7\xc0" + struct.pack("<i", last) + b"\xc9\xc3")
    else:
        code.extend(struct.pack("<4I", 0xd2800000 | last << 5, 0xaa1d03fc, 0xa8c17b9d, 0xd65f03c0))
    return bytes(code)


def rejections():
    decl = "enum A {X,Y} enum B {X,Y}\n"
    for body, code in [
        ("enum Empty {}", "E83"), ("enum i64 {N}", "E15"), ("enum A {Z}", "E15"),
        ("enum C {X,X}", "E15"), ("fn main(x:A)=match x {X:1,Y:2}", "E24"),
        ("fn main():A=A.X", "E24"), ("fn f():A=0", "E12"), ("fn f():A=B.X", "E12"),
        ("fn main()=if A.X==B.X {1} else {2}", "E12"),
        ("fn main()=if A.X {1} else {2}", "E11"), ("fn main()=A.X+A.Y", "E10"),
        ("fn main()={let x=A.X; len(x)}", "E12"), ("fn main()={let x=A.X; x[0]}", "E12"),
        ("fn f():A=A.Z", "E84"), ("fn main()=match true {true:[1],false:[2]}", "E12"),
        ("fn main()={let a=[2]; match true {true:{let b=a; b[0]},false:0}}", "E19"),
        ("fn main()=match A.X {X:1,Y:2,A.Y:3}", "E86"),
        ("fn main()=0 law falseClaim(k:A)=k==A.X", "E34"),
        ("fn main()=0 never wrong(k:A)=k==A.Y", "E35"),
        ("fn f(k:A):A ens out==A.X = k", "E33"),
        ("fn f(k:A) req k!=A.X && k!=A.Y = 1", "E37"),
        ("fn main()={let x=match A.X {X:1,Y:2}; prove x==2; x}", "E36"),
    ]:
        yield decl+body, code, ()
    yield SAFE.replace("prove x==0", "prove x!=0"), "E36", ()
    yield SAFE.replace("100/x", "100/0"), "E31", ()
    yield SAFE.replace("x==0) =", "x!=0) ="), "E33", ()
    yield decl+"raw fn bad():A=A.Y", "E62", ("--raw",)
    yield decl+"raw fn bad(x:A)=match x {X:1,Y:2}", "E62", ("--raw",)
    yield EFFECTS.replace("choose(c,hit(0))", "choose(0,hit(0))"), "E12", ("--io",)
    yield EFFECTS.replace("var c=Color.Blue", "var c=1"), "E12", ("--io",)
    yield EFFECTS.replace("if c==Color.Red", "if c"), "E12", ("--io",)
    yield table(ORDER).replace("V63}", "V63,V64}"), "E83", ()
    yield table(ORDER).replace("V63:164", "V1:164"), "E86", ()
    yield table(ORDER).replace("V63:164,", ""), "E87", ()
    yield table(ORDER).replace("V63:164", "V63:164,V63:165"), "E86", ()


def backend(work, arch, runner):
    source, binary = work/"case.kn", work/"image"
    compiler = ROOT/("kern" if arch == "x86_64" else "kern-cross")

    def build(program, *flags):
        source.write_text(program)
        run(compiler, "build", source, "--target", arch, *flags, "-o", binary)
        return binary.read_bytes()

    def check(expected, *args):
        result = run(*runner, binary, *map(str, args))
        if (result.stdout, result.stderr) != (expected, b""):
            raise AssertionError((arch, expected, result))

    build(EFFECTS, "--io", "--no-solver")
    check(b"25 3")
    build(SAFE)
    for n in (-5, -1, 0, 1, 5):
        check(f"{7 if n == 0 else 100//n}\n".encode(), n)
    ghost = "{let k=Kind.Zero; match k {Zero:true,Other:false}}"
    bare = "enum Kind {Zero, Other} fn main()={42}"
    if build(bare) != build(bare.replace("{42}", "{prove "+ghost+"; 42}")):
        raise AssertionError("ghost local changed executable")
    cases = 0
    for order in [*permutations(range(4)), ORDER, list(reversed(ORDER))]:
        calls = [f"at(K.V{i})" for i in range(len(order))]
        image = build(table(order) + "task {proc main(){" +
                      "".join(f"number(1,{c});byte(1,10);" for c in calls) +
                      "return 0;}}", "--io", "--no-solver")
        if image.count(native_chain(arch, order)) != 1:
            raise AssertionError((arch, "different dispatch chain", order))
        check("".join(f"{i+101}\n" for i in range(len(order))).encode())
        cases += len(order)
    count = 0
    for program, expected, flags in rejections():
        source.write_text(program)
        result = run(compiler, "--json", "check", source, "--target", arch, *flags, status=1)
        row = json.loads(result.stderr.splitlines()[-1])
        if row["code"] != expected or (expected=="E87" and "V63" not in row["message"]):
            raise AssertionError((program, expected, row))
        count += 1
    print(arch, cases, "dispatched labels,", count, "rejections, exact chains and effects checked")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        replay(Path(tmp))
        backend(Path(tmp), "x86_64", [])
        backend(Path(tmp), "aarch64", ["qemu-aarch64-static"])
