"""Unscored replay of the pure, one-child conjunction and its memory authority model."""
import argparse
from itertools import product
import json
from pathlib import Path
import platform
import re
import shutil
import struct
import tempfile

from listing_proofs import CONTRACT, ROOT, digest, need, run

LAW = "d4aa7e0b8091298ed768d0a7c64d3eb91d8122ed09d9157cc301f54f310e93cb"
PINS = {
    "examples/parallel.kn": "5d122e9f2cb0d5f8b9f4e0c8e6d6fe027d32d50ccc4d6ee3c0da70482175ad77",
    "proofs/Foundations.lean": "9168701f6417b474075b09ddb9b4d609273aa8b5978b8fe9fb4b2e8ca4efd38f",
    "src/parallel.s": "4785a6c0c52a96a252249330887e230c8182f9de4042091cef08bd3cbb91bd61",
    "native/aarch64/templates.s": "38f026f3b8dec3f9b8c1cc57d5a1edfa6810cd4cd9303e1a4efca31e1aa33b08",
}
SMT = "686a835f47b6d416f4e2cb1abf9e23b6d4b103e38c4ea9a85944610293b22246"
VALUES = [-(2**63), -1, 0, 1, 42, 99, 100, 2**63-1]
BLOCKS = ["range", "setup", "fork", "left", "finish", "savePid", "right", "wait", "result"]
CUTS = {
    "x86_64": [0xb0, 0xfe, 0x129, 0x158, 0x1a6, 0x1b2, 0x1b3, 0x201, 0x247, 0x273],
    "aarch64": [0xb0, 0x130, 0x170, 0x1a8, 0x210, 0x220, 0x224, 0x28c, 0x2e4, 0x320],
}

# Project arbitrary byte spans into three conservative slots. Equal logical
# spaces share a slot even when the original byte intervals are disjoint.
BRIDGE = """import Foundations
import Parallel
open Parallel

def slot : Space → Nat
  | .image => 0
  | .localTo false => 1
  | .localTo true => 2

def owner : Foundations.Policy := fun _ i => if i = 0 then none else some (i-1)
def project (e : Access) : Foundations.Event :=
  ⟨e.point.phase,e.point.child.toNat,e.point.step,slot e.space,e.writes⟩

theorem permits (e : Access) (h : authorized e) : Foundations.admitted owner (project e) := by
  unfold Foundations.admitted project
  cases space : e.space with
  | image => exact no_shared_store _ h space
  | localTo who =>
    have same := owner_only _ h who space
    cases who <;> simp [owner,slot,same]

theorem overlapping (a b : Access) (bad : conflict a b) :
    Foundations.conflicts (project a) (project b) := by
  unfold Foundations.conflicts project
  dsimp only
  rw [bad.1.1]
  exact ⟨Nat.lt_add_of_pos_right (by decide), Nat.lt_add_of_pos_right (by decide), bad.2⟩

theorem actor_eq (a b : Bool) : a.toNat = b.toNat → a = b := by
  cases a <;> cases b <;> decide

theorem lift_before (a b : Access) (h : Foundations.before (project a) (project b)) :
    Parallel.before a b := by
  rcases h with early | ⟨phase,actor,step⟩
  · exact .inl early
  · exact .inr ⟨phase,actor_eq _ _ actor,step⟩

theorem bridge (t : Schedule) (a b : Access) (ha : issued t a) (hb : issued t b)
    (different : a ≠ b) (bad : conflict a b) : Parallel.before a b ∨ Parallel.before b a := by
  have apart : (a.point.phase,a.point.child.toNat,a.point.step) ≠
      (b.point.phase,b.point.child.toNat,b.point.step) := by
    intro h
    obtain ⟨same,rest⟩ := Prod.mk.inj h
    obtain ⟨actor,step⟩ := Prod.mk.inj rest
    exact different (single_point _ _ _ ha hb
      ((Point.mk.injEq _ _ _ _ _ _).mpr ⟨same,actor_eq _ _ actor,step⟩))
  exact (Foundations.law006 owner _ _ (permits _ (issued_authorized t a ha))
    (permits _ (issued_authorized t b hb)) (overlapping a b bad) apart).imp
      (lift_before a b) (lift_before b a)

#print axioms permits
#print axioms overlapping
#print axioms actor_eq
#print axioms lift_before
#print axioms bridge
"""


def law(file):
    if file is None:
        file = ROOT / ".research/contracts/language_goal_v0_1/formal_laws.md"
        if not file.exists():
            return dict(id="LAW-006", spec_digest=LAW, contract_available=False)
    raw = file.read_bytes()
    need(digest(raw) == CONTRACT, "unexpected formal laws")
    begin = raw.index(b"### LAW-006 ")
    end = raw.index(b"\n## Fixed-string", begin)
    need(digest(raw[begin:end]) == LAW, "changed LAW-006 section")
    return dict(id="LAW-006", spec_digest=LAW, contract_available=True, file_digest=CONTRACT,
                span=[begin, end], symbols=["parallel_pair", "main", "in_range", *BLOCKS])


def obligations(work, compiler, solver, flags):
    stream = run(work, [compiler, "smt", "parallel.kn", *flags]).stdout
    need(digest(stream) == SMT and stream.count(b"(check-sat)") == 4, "changed obligation script")
    check = run(work, [solver, "-in"], stream)
    need(check.stdout == b"unsat\n"*4 and not check.stderr, check)
    return stream


def negative_programs(work, compiler, flags):
    cases = [
        ("move", "E19", "fn main()={let a=[1];if both({let b=a;b[0]>0},a[0]>0){1}else{0}}"),
        ("assign", "E02", "fn main()={let a=[1];if both({a[0]=2;true},a[0]>0){1}else{0}}"),
        ("atomic", "E17", "fn main(x)=if both(false,{let b=atomic(x);b>1}){0}else{1}"),
        ("guard", "E31", "fn main(x)=if both(x!=0,6/x>1){0}else{1}"),
        ("unreachable", "E31", "fn main(x)=if both(false,6/x>1){0}else{1}"),
        ("task", "E81", "task {proc main(){return 0;}}"),
        ("raw", "E81", "raw fn main(x)=x"),
    ]
    results = []
    for label, code, source in cases:
        (work/"bad.kn").write_text(source)
        extra = {"task": ["--io"], "raw": ["--raw"]}.get(label, [])
        command = ["--json", "build", "bad.kn", *flags, *extra, "-o", "rejected.elf"]
        p = run(work, [compiler, *command], code=1)
        detail = json.loads(p.stderr)
        need(not p.stdout and detail["level"] == "error" and detail["code"] == code, (label, detail))
        need(not (work/"rejected.elf").exists(), "published output on rejection")
        results.append(dict(label=label, source=source, command=command, expected=code, observed=detail))
    return results


def extract(raw, target):
    cuts = CUTS[target]
    arm = target == "aarch64"
    machine = 183 if arm else 62
    need(raw[:6] == b"\x7fELF\x02\x01" and int.from_bytes(raw[18:20], "little") == machine, target)
    need(int.from_bytes(raw[24:32], "little") == cuts[-1] + (8 if arm else 0), "wrong body end")
    need(struct.unpack_from("<II", raw, 64) == (1, 5), "expected one RX load segment")
    need(struct.unpack_from("<II", raw, 120) == (0x6474e551, 6), "expected RW stack")
    body = raw[cuts[0]:cuts[-1]]
    units = list(struct.unpack(f"<{len(body)//4}I", body)) if arm else list(body)
    ranges = {}
    for label, start, end in zip(BLOCKS, cuts[:-1], cuts[1:], strict=True):
        ranges[label] = dict(span=[start, end], sha256=digest(raw[start:end]), hex=raw[start:end].hex())
    return units, ranges


def compile_target(work, compiler, target, prefix, solver):
    flags = ["--parallel", "--target", target]
    stream = obligations(work, compiler, solver, flags)
    (work/(target+".smt2")).write_bytes(stream)
    out = "parallel."+target
    p = run(work, [compiler, "build", "parallel.kn", *flags, "-o", out])
    need(not p.stdout and not p.stderr, p)
    image = (work/out).read_bytes()
    units, ranges = extract(image, target)
    runs = []
    for x, y in product(VALUES, repeat=2):
        p = run(work, [*prefix, "./"+out, str(x), str(y)])
        expected = int(0 <= x < 100 and 0 <= y < 100)
        need(p.stdout == f"{expected}\n".encode() and not p.stderr, (x, y, p))
        runs.append(dict(x=x, y=y, expected=expected, output=int(p.stdout), status=p.returncode,
                         stdout_hex=p.stdout.hex(), stderr_hex=p.stderr.hex()))
    need(digest(image) == digest((work/out).read_bytes()), "replaced executable")
    return units, dict(emulated=bool(prefix), runner=prefix, flags=flags, subject_artifact_digest=digest(image),
                       artifact=out, blocks=ranges, runs=runs, rejected=negative_programs(work, compiler, flags),
                       smt=dict(sha256=digest(stream), queries=4, answers=["unsat"]*4))


def bind(target, units, trace):
    arch = "x86" if target == "x86_64" else "arm"
    inputs = ",".join(f"({v['x']},{v['y']})" for v in trace["runs"])
    outputs = ",".join(f"some {v['output']}" for v in trace["runs"])
    good = f"""
def raw_{arch} : List Nat := {units}
theorem exact_{arch} : raw_{arch} = body .{arch} := by decide
theorem fields_{arch} : fields .{arch} raw_{arch} = intended .{arch} := by
  rw [exact_{arch}, layout_fields]
theorem result_{arch} (pid x y : Int) (pos : 0 < pid) :
    boundJoin .{arch} (fields .{arch} raw_{arch}) pid pid (normal (inRange x)) (inRange y) = some 1 ↔
      0 ≤ x ∧ x < 100 ∧ 0 ≤ y ∧ y < 100 :=
  bound_example _ _ exact_{arch} pid x y pos
def inputs_{arch} : List (Int × Int) := [{inputs}]
theorem outputs_{arch} :
    inputs_{arch}.map (fun args => exampleResult .{arch} 1 args.1 args.2) = [{outputs}] := by decide
#print axioms exact_{arch}
#print axioms fields_{arch}
#print axioms result_{arch}
#print axioms outputs_{arch}
"""
    # Change the clone sharing flag, branch displacement, exit tag and wait bias
    # in inert Lean data only. Never execute a mutated binary.
    mutations = ([(0x12b, 1), (0x154, 1), (0x1a8, 1), (0x225, 1)] if arch == "x86"
                 else [(0x170, 1<<13), (0x1a4, 1), (0x210, 1<<10), (0x2b8, 1<<13)])
    stride = 1 if arch == "x86" else 4
    bad = []
    for offset, mask in mutations:
        copy = units.copy()
        copy[(offset-176)//stride] ^= mask
        bad.append(f"example : fields .{arch} {copy} = intended .{arch} := by decide")
    return good, bad


def replay(work, name, lean, checker):
    source = (work/(name+".lean")).read_text()
    p = run(work, [lean, "-j1", "-t0", "-DwarningAsError=true", "-o", name+".olean", name+".lean"])
    log = (p.stdout+p.stderr).decode()
    (work/(name+".log")).write_text(log)
    checked = {}
    # Foundations carries its own published set of kernel queries.
    for item in re.findall(r"^#print axioms (\w+)", source, re.M):
        full = name+"."+item if name in {"Parallel", "Foundations"} else item
        pattern = r"^'"+re.escape(full)+r"' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])$"
        matches = re.findall(pattern, log, re.M)
        need(len(matches) == 1, (full, matches))
        checked[full] = matches[0].split(", ") if matches[0] else []
        need(set(checked[full]) <= {"propext", "Quot.sound"}, (full, checked[full]))
    expected = {"Foundations":15, "Parallel":35, "Bridge":5, "Observed":8}
    need(len(checked) == expected[name], (name, len(checked)))
    if name != "Foundations":
        theorem_names = set(re.findall(r"^theorem (\w+)", source, re.M))
        need(theorem_names == {k.split(".")[-1] for k in checked}, "incomplete theorem inventory")
    p = run(work, [checker, "-v", name])
    log = p.stdout+p.stderr
    need(("replaying "+name).encode() in log, log)
    (work/(name+".replay")).write_bytes(log)
    return checked


def kernel(work, lean, checker, good, bad):
    checked = {}
    (work/"Bridge.lean").write_text(BRIDGE)
    for name in ("Foundations", "Parallel", "Bridge"):
        checked[name] = replay(work, name, lean, checker)
    intro = ["import Bridge", "open Parallel", "set_option maxRecDepth 8192", "set_option maxHeartbeats 3000000"]
    names = [f"#check {k}" for group in checked.values() for k in group]
    (work/"Observed.lean").write_text("\n".join(intro+names+good)+"\n")
    checked["Observed"] = replay(work, "Observed", lean, checker)
    bad += [
        "example : join .arm 7 8 0x3100 true = some 1 := by decide",
        "example : join .x86 7 7 0x3109 false = some 0 := by decide",
        "example : join .arm 7 7 0x10003100 true = some 1 := by decide",
        "example : runPair .x86 7 7 (normal false) none = some 0 := by decide",
        "example : authority ⟨⟨1,true,0⟩,.image,0,8,true,false⟩ := by unfold authority; dsimp only; decide",
        "example : authority ⟨⟨1,true,0⟩,.localTo false,0,8,true,false⟩ := by unfold authority; dsimp only; decide",
        "example : authority ⟨⟨1,true,0⟩,.localTo true,0,8,false,true⟩ := by unfold authority; dsimp only; decide",
    ]
    start = len(intro)+1
    (work/"Rejected.lean").write_text("\n".join(intro+bad)+"\n")
    p = run(work, [lean, "-j1", "-t0", "Rejected.lean"], code=1)
    log = p.stdout+p.stderr
    (work/"Rejected.log").write_bytes(log)
    lines = re.findall(rb"Rejected.lean:(\d+):\d+: error", log)
    need(list(map(int, lines)) == list(range(start, start+len(bad))), log[-1200:])
    need(log.count(b"proved that the proposition") == len(bad), log[-1200:])
    return checked, len(bad)


def execute(work, contract):
    need(platform.system() == "Linux" and platform.machine() == "x86_64", "requires Linux x86-64")
    binding = law(contract)
    for name, expected in PINS.items():
        need(digest((ROOT/name).read_bytes()) == expected, "changed binding, review "+name)
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    emulator = Path(shutil.which("qemu-aarch64-static")).resolve()
    solver = ROOT/".venv/bin/z3"
    if not solver.exists():
        solver = Path("/usr/bin/z3")
    tools = [lean, checker, emulator, solver, ROOT/"kern", ROOT/"kern-cross"]
    hashes = {str(p): digest(p.read_bytes()) for p in tools}
    files = ["examples/parallel.kn", "proofs/Foundations.lean", "proofs/Parallel.lean"]
    for f in files:
        shutil.copyfile(ROOT/f, work/Path(f).name)
    traces, equations, mutations = {}, [], []
    for target, compiler, prefix in [("x86_64", ROOT/"kern", []), ("aarch64", ROOT/"kern-cross", [str(emulator)])]:
        units, trace = compile_target(work, compiler, target, prefix, solver)
        good, bad = bind(target, units, trace)
        equations.append(good)
        mutations.extend(bad)
        traces[target] = trace
    checked, refuted = kernel(work, lean, checker, equations, mutations)
    need(hashes == {str(p):digest(p.read_bytes()) for p in tools}, "tool changed")
    dependencies = [*(ROOT/path for path in files), ROOT/"proofs/Parallel.md", Path(__file__).resolve(),
                    ROOT/"tests/listing_proofs.py", ROOT/"Makefile", ROOT/"src/crc.inc",
                    ROOT/"native/aarch64/ops.inc", ROOT/"native/aarch64/templates.s",
                    *sorted((ROOT/"src").glob("*.s")), *sorted((ROOT/"native/task").glob("*.s"))]
    manifest = {f.name:digest(f.read_bytes()) for f in sorted(work.iterdir()) if f.is_file()}
    need(all(manifest[Path(f).name] == digest((ROOT/f).read_bytes()) for f in files), "changed input")
    result = dict(purpose="public development controls", scoring=False, status="NOT_RUN", digest_algorithm="SHA-256",
                  law=binding, subject_implementation_digest=PINS["examples/parallel.kn"], host=platform.platform(),
                  inputs={str(f.relative_to(ROOT)):digest(f.read_bytes()) for f in dependencies},
                  files=manifest, tools=hashes, assumptions="proofs/Parallel.md", traces=traces,
                  lean=run(work, [lean, "--version"]).stdout.decode(), checked=checked,
                  refuted=refuted, replay="python3 -B tests/parallel_proofs.py")
    (work/"evidence.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print("Lean replay", {k:len(v) for k, v in checked.items()}, "refutations", refuted)
    for arch, trace in traces.items():
        print(arch, "emulated" if trace["emulated"] else "host", len(trace["runs"]), "executions,",
              len(trace["rejected"]), "compiler rejections,", trace["subject_artifact_digest"])
    print("LAW-006 remains NOT_RUN. No acceptance scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, help="require the original v0.1 formal_laws.md")
    parser.add_argument("--out", type=Path, help="retain the checks in a new directory")
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(mode=0o700)
        execute(args.out.resolve(), args.contract)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            execute(Path(tmp), args.contract)


if __name__ == "__main__":
    main()
