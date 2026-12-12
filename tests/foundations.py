"""Public replay for the six foundation laws. No acceptance or performance scoring."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "proofs/foundations.kn"
LEAN = ROOT / "proofs/Foundations.lean"
KERN = ROOT / "kern"
CROSS = ROOT / "kern-cross"
MAX = 2**63 - 1
MIN = -2**63
CONTRACT = "34cc848bfa33cce2ec761c99fb9c6e7d93e0f80265d848fea8ad6fe86968e8c3"
SAT = {5, 16, 20, 24, 30, 34, 37, 42, 49, 53, 54, 57, 58, 61, 62, 65, 68, 69, 72}
SYMBOLS = {
    "LAW-001": ["successor", "successor_differs", "successor_fixed"],
    "LAW-002": ["midpoint", "middle", "main"],
    "LAW-003": ["index", "read4", "accepted_bad_index", "exact_read", "outside_read", "main"],
    "LAW-004": ["checked_add", "add_byte", "wrapped", "main"],
    "LAW-005": ["read4"],
    "LAW-006": [],
}
EXTERNAL = """law rounded(a,b) req a>=0 && a<=b = main(0,a,b)==(a+b)/2
law reversed(a,b) req b<a = main(0,a,b)==-2
law valid(n,i) req n>=0 = main(1,n,i)==if i>=0 && i<n {i} else {-1}
law element(i,x) req x>=0 = main(2,i,x)==if i==0 {x} else {if i==1 {23} else {if i==2 {47} else {if i==3 {89} else {-1}}}}
law byte(a:u8,b:u8) = main(3,a,b)==if a+b<=255 {a+b} else {-1}
law wide(a,b) req a>=0 && b>=0 = main(4,a,b)==if a+b<=9223372036854775807 {a+b} else {-1}
"""


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def need(ok, detail):
    if not ok:
        raise AssertionError(detail)


def run(*args, wd=ROOT, stdin=None, status=0):
    p = subprocess.run(args, cwd=wd, capture_output=True, timeout=60, input=stdin,
                       env=dict(os.environ, LEAN_PATH=str(wd)))
    need(p.returncode == status, (args, p.returncode, p.stdout, p.stderr))
    return p


def reference(contract):
    data = contract.read_bytes()
    need(digest(data) == CONTRACT, "expected the original v0.1 formal_laws.md")
    sections = {}
    for i, (key, names) in enumerate(SYMBOLS.items(), 1):
        start = data.index(b"### " + key.encode() + b" ")
        end = data.index(b"\n### LAW-" if i < 6 else b"\n## Fixed-string", start)
        sections[key] = dict(spec_digest=digest(data[start:end]), byte_span=[start, end],
                             symbols=names, status="NOT_RUN")
    return sections


def positive():
    for a, b in [(0, 0), (0, 1), (1, 0), (-1, 0), (1, 1), (0, MAX),
                 (MAX, MAX), (MAX-1, MAX), (MAX-4, MAX-1), (MIN, MAX)]:
        yield (0, a, b), (a+b)//2 if 0 <= a <= b else -2
    for size in (-1, 0, 1, 4, MAX):
        for index in (MIN, -1, 0, size-1, size, MAX):
            yield (1, size, index), -2 if size < 0 else (index if 0 <= index < size else -1)
    for index in (MIN, -1, 0, 1, 2, 3, 4, MAX):
        yield (2, index, MAX), [MAX, 23, 47, 89][index] if 0 <= index < 4 else -1
    for op, top in [(3, 255), (4, MAX)]:
        for a, b in [(0, 0), (0, top), (top, 0), (top-1, 1), (top, 1),
                     (top-1, 2), (top, top), (-1, 0), (1, -1), (256, 1)]:
            want = -2 if not (0 <= a <= top and 0 <= b <= top) else (
                a+b if a+b <= top else -1)
            yield (op, a, b), want
    yield (2, 0, -1), -2
    yield (5, 0, 1), -2


def rejected(work):
    cases = [
        ("E17", "fn spin()=spin() law contradiction()=spin()!=spin()"),
        ("E17", "law hole()=admit"),
        ("E17", "law hole()=sorry"),
        ("E34", "law impossible()=false"),
        ("E37", "law empty(n:nat) req n<0 = false"),
        ("E14", "fn main()={let a=[];len(a)}"),
        ("E20", "fn main()={let a=[1,2];let b=[9];b[len(a)-1]}"),
        ("E20", "fn main()={let a=[1];a[-1]}"),
        ("E20", "fn main()={let a=[1];a[1]}"),
        ("E18", "fn main()={let a=[1];let b=a;a[0]+b[0]}"),
        ("E18", "fn main()={let a=[1];let b=a;let c=b;c[0]+b[0]}"),
        ("E17", "fn main()={let a=[a[0]];a[0]}"),
        ("E17", "fn main()={let x=x;x}"),
        ("E62", 'raw fn spoof(x)=bytes(x) "90" law pretend(x)=spoof(x)==x'),
        ("E62", 'raw fn f(x) ens out==0=bytes(x) "90" fn main(x)=f(x)'),
        ("E17", "fn main()=spawn(1)"),
        ("E17", "fn main()=atomic(1)"),
        ("E02", "fn main()={let a=[1];a[0]=4;a[0]}"),
    ]
    src = SOURCE.read_text()
    for old, new, code in [
        ("n+1", "n", "E34"),
        ("lo+(hi-lo)/2", "(lo+hi)/2", "E30"),
        ("a<=top-b", "a<top-b", "E33"),
        ("[a,b,c,d]", "[a,c,b,d]", "E34"),
        ("i>=0 && i<n {i}", "i>=0 && i<=n {i}", "E33"),
    ]:
        need(src.count(old) == 1, old)
        cases.append((code, src.replace(old, new)))
    receipts = []
    for i, (code, text) in enumerate(cases):
        file = work / f"bad{i}.kn"
        output = work / "unpublished"
        file.write_text(text)
        output.write_bytes(b"unchanged")
        flags = ["--raw"] if text.startswith("raw ") else []
        p = run(KERN, "build", file, *flags, "-o", output, status=1)
        need(code.encode() in p.stderr and output.read_bytes() == b"unchanged", (code, p.stderr))
        receipts.append(dict(source=file.name, expected=code, actual=p.stderr.decode()))
    return receipts


def check_script(work, flags, solver):
    script = run(KERN, "smt", SOURCE, *flags).stdout
    (work / "queries.smt2").write_bytes(script)
    results = run(solver, "-in", stdin=script).stdout
    (work / "answers.txt").write_bytes(results)
    want = [b"sat" if n in SAT else b"unsat" for n in range(1, 73)]
    need(script.count(b"(check-sat)") == len(want) and results.split() == want,
         "unexpected SMT reply or changed obligation layout")
    p = run(KERN, "check", SOURCE, *flags, "--no-solver", status=1)
    need(b"E47" in p.stderr, "unchecked proof backend")
    return dict(queries=72, sat=sorted(SAT), solver=run(solver, "--version").stdout.decode())


def compile_images(work, flags):
    native = work / "native"
    run(KERN, "build", SOURCE, *flags, "-o", native)
    images, executions = {}, {}
    for arch, machine in [("x86_64", 62), ("aarch64", 183)]:
        target = work / arch
        run(CROSS, "build", SOURCE, *flags, "--target", arch, "-o", target)
        run(KERN, "audit", target)
        data = target.read_bytes()
        need(struct.unpack_from("<HH", data, 16) == (3, machine), "wrong target")
        if arch == "x86_64":
            need(data == native.read_bytes(), "different host and cross compiler output")
        runner = [] if arch == "x86_64" else ["qemu-aarch64-static"]
        results = []
        for args, expected in positive():
            output = run(*runner, target, *map(str, args)).stdout
            need(output == f"{expected}\n".encode(), (arch, args, output, expected))
            results.append(dict(input=args, expected=expected, stdout=output.decode(), exit=0))
        images[arch] = data
        executions[arch] = dict(artifact_digest=digest(data), runner=runner or ["native"],
                                executions=results)
    return images, executions


def bindings(images):
    declarations = ["import Foundations", "open Foundations"]
    mutations = []
    for arch, target, sites in [
        ("x86_64", "amd64", [(176, 243), (538, 637)]),
        ("aarch64", "arm64", [(176, 292), (768, 940)]),
    ]:
        for name, (start, stop) in zip(("midBody", "addBody"), sites, strict=True):
            blob = images[arch][start:stop]
            units = list(blob) if arch == "x86_64" else list(struct.unpack(f"<{len(blob)//4}I", blob))
            def equation():
                return f"example : {name} .{target} = {units} := by rfl"
            declarations.append(equation())
            # Change the final add opcode or the signed comparison result.
            if arch == "x86_64":
                i = -4 if name == "midBody" else units.index(0x9e)
                units[i] ^= 0x28 if name == "midBody" else 1
            else:
                i = -4 if name == "midBody" else units.index(0x9a9fc7e0)
                units[i] ^= 0x40000000 if name == "midBody" else 0x1000
            mutations.append(equation())
    return declarations, mutations


def replay(work, images, lean, checker):
    shutil.copyfile(LEAN, work / LEAN.name)
    def compile_module(name):
        p = run(lean, "-j1", "-t0", "-DwarningAsError=true", "-o", name + ".olean",
                name + ".lean", wd=work)
        (work / (name + ".log")).write_bytes(p.stdout + p.stderr)
        replayed = run(checker, "-v", name, wd=work)
        log = replayed.stdout + replayed.stderr
        need(b"replaying " + name.encode() in log, log)
        (work / (name + ".replay")).write_bytes(log)
        return p.stdout.decode()
    assumptions = compile_module("Foundations")
    theorems = re.findall(r"^theorem (\w+)", LEAN.read_text(), re.M)
    for name in theorems:
        need(f"'Foundations.{name}'" in assumptions, name)
    for used in re.findall(r"depends on axioms: \[([^\]]*)\]", assumptions):
        need(set(used.split(", ")) <= {"propext", "Quot.sound"}, used)
    good, bad = bindings(images)
    good.extend(f"#check Foundations.{name}" for name in theorems)
    (work / "Bodies.lean").write_text("\n".join(good) + "\n")
    compile_module("Bodies")
    bad += [
        "example (j : Index [1,2]) : Nat := atIndex [1] j",
        "example : admitted owners ⟨0,2,0,1,true⟩ := by rfl",
        "example : admitted owners ⟨0,1,0,0,true⟩ := by rfl",
        "example : access exampleRegion (permit exampleRegion) 1 0 .read = "
        ".ok ⟨1024, ⟨0, by decide⟩, exampleRegion⟩ := by rfl",
    ]
    (work / "Invalid.lean").write_text("\n".join(good[:2] + bad) + "\n")
    p = run(lean, "-j1", "-t0", "Invalid.lean", wd=work, status=1)
    log = p.stdout + p.stderr
    (work / "Invalid.log").write_bytes(log)
    lines = {int(i) for i in re.findall(rb"Invalid.lean:(\d+):\d+: error", log)}
    need(lines == set(range(3, 3+len(bad))), log)
    return dict(lean=run(lean, "--version").stdout.decode(), assumptions=assumptions,
                theorems=theorems, negative=len(bad))


def execute(work, contract):
    spec = reference(contract)
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    solver = ROOT / ".venv/bin/z3"
    if not solver.exists():
        solver = Path("/usr/bin/z3")
    laws = work / "external.kn"
    laws.write_text(EXTERNAL)
    flags = ["--strict", "--laws", laws]
    run(KERN, "check", SOURCE, *flags)
    script = check_script(work, flags, solver)
    images, traces = compile_images(work, flags)
    negative = rejected(work)
    replayed = replay(work, images, lean, checker)
    tools = [KERN, CROSS, solver, lean, checker, Path(shutil.which("qemu-aarch64-static"))]
    evidence = dict(
        purpose="public controls", scoring=False, hash="SHA-256",
        spec_digest=CONTRACT, laws=spec, flags=["--strict", "--laws", "external.kn"],
        subject_implementation_digest=digest(SOURCE.read_bytes()),
        inputs={str(f.relative_to(ROOT)): digest(f.read_bytes())
                for f in [SOURCE, LEAN, Path(__file__).resolve(), ROOT / "proofs/Foundations.md"]},
        tools={str(f): digest(f.read_bytes()) for f in tools},
        files={f.name: digest(f.read_bytes()) for f in sorted(work.iterdir()) if f.is_file()},
        traces=traces, rejected=negative, reference=replayed, solver=script,
        assumptions="Foundations.md", replay="python3 -B tests/foundations.py")
    (work / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"{len(replayed['theorems'])} Lean theorems, four exact function layouts, "
          f"{script['queries']} solver responses, {len(negative)} rejected Kern programs, "
          f"{replayed['negative']} rejected Lean controls")
    for arch, trace in traces.items():
        print(arch, trace["runner"][0], len(trace["executions"]), "executions",
              trace["artifact_digest"])
    print("Public development controls only. All six acceptance statuses remain NOT_RUN.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path,
                        default=ROOT / ".research/contracts/language_goal_v0_1/formal_laws.md")
    parser.add_argument("--out", type=Path, help="preserve controls in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        execute(args.out.resolve(), args.contract)
    else:
        with tempfile.TemporaryDirectory() as temporary:
            execute(Path(temporary), args.contract)


if __name__ == "__main__":
    main()
