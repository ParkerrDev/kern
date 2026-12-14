"""Exercise checked shifts on both backends and replay the signed arithmetic model."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
LOW, HIGH = -(1 << 63), (1 << 63) - 1
OPS = ("shl", "shr", "ushr")
TRAP = b"kern: task failed (I/O, range or overflow)\n"
# A data-driven probe. Reconstruct signed words without using any shift.
PROGRAM = """
task {
  buf data[17];
  proc value(start) {
    var x=data[start];
    if x>=128 { x=x-256; }
    var i=start+1;
    while i<start+8 {
      x=x*256+data[i];
      i=i+1;
    }
    return x;
  }
  proc main() {
    while true {
      let n=read(0,data,0,17);
      if n==0 { return 0; }
      if n!=17 { return 3; }
      let x=value(1);
      let k=value(9);
      if data[0]==0 { number(1,shl(x,k)); }
      if data[0]==1 { number(1,shr(x,k)); }
      if data[0]==2 { number(1,ushr(x,k)); }
      byte(1,10);
    }
    return 0;
  }
}
"""


def cases():
    for n in range(64):
        lo, hi = LOW // 2**n, HIGH // 2**n
        for x in sorted({LOW, HIGH, lo, hi, -7, -1, 0, 1, 7, lo+1, hi-1}):
            if lo <= x <= hi:
                yield 0, x, n, x * 2**n
            yield 1, x, n, x // 2**n
            yield 2, x, n, (x % 2**64) // 2**n if n else x
        if n:
            yield 0, lo-1, n, None
            yield 0, hi+1, n, None
    for op in range(len(OPS)):
        for n in (LOW, -65, -1, 64, 65, 2**32, HIGH):
            yield op, 0, n, None


def check_code(arch, code):
    # Each compare must precede its operation. All four failure branches
    # in the compiled probe must target the same earlier error routine.
    if arch == "x86_64":
        guard = "4883f9400f83"
        bodies = ["4889c248d3e04889c648d3fe4839d60f85", "48d3f8", "48d3e8"]
    else:
        guard = "3f0001f143000054"
        bodies = ["0220c19a4328c19a7f0000ebe00302aa40000054", "0028c19a", "0024c19a"]

    def target(i):
        word = int.from_bytes(code[i:i+4], "little", signed=True)
        if arch == "x86_64":
            return i + 4 + word
        if word >> 26 != 5:
            raise AssertionError("expected an unconditional ARM branch")
        return i + (((word & 0x3ffffff) ^ 0x2000000) - 0x2000000) * 4

    guard = bytes.fromhex(guard)
    offsets = [m.end() for m in re.finditer(re.escape(guard), code)]
    targets = set()
    for i, body in zip(offsets, bodies, strict=True):
        op = bytes.fromhex(body)
        if not code.startswith(op, i+4):
            raise AssertionError((arch, i, body))
        targets.add(target(i))
        if body == bodies[0]:
            targets.add(target(i+4+len(op)))
    if len(targets) != 1 or not 0 < min(targets) < min(offsets):
        raise AssertionError((arch, targets))


def check_backend(work, arch, runner):
    src, binary = work/"shifts.kn", work/arch
    src.write_text(PROGRAM)
    subprocess.run([ROOT/"kern-cross", "build", src, "--io", "--no-solver", "--target", arch,
                    "-o", binary], check=True, timeout=10)
    subprocess.run([ROOT/"kern", "audit", binary], check=True, timeout=10)
    check_code(arch, binary.read_bytes())
    success = bytearray()
    expected = bytearray()
    failures = []
    for op, x, n, result in cases():
        record = bytes([op])+x.to_bytes(8, "big", signed=True)+n.to_bytes(8, "big", signed=True)
        if result is None:
            failures.append(record)
        else:
            success.extend(record)
            expected.extend(f"{result}\n".encode())
    # A regular file ensures the batch is read in whole 17-byte records.
    with tempfile.TemporaryFile(dir=work) as f:
        f.write(success)
        f.seek(0)
        run = subprocess.run([*runner, binary], stdin=f, capture_output=True, timeout=15)
        if (run.returncode,run.stdout,run.stderr) != (0,expected,b""):
            raise AssertionError((arch,run.returncode,run.stderr[:128]))
    for record in failures:
        run = subprocess.run([*runner, binary], input=record, capture_output=True, timeout=10)
        if (run.returncode,run.stdout,run.stderr) != (2,b"",TRAP):
            raise AssertionError((arch, record.hex(), run))
    print(arch, len(success)//17, "exact results,", len(failures), "checked failures")


def replay(work):
    lean = Path(shutil.which("lean")).resolve()
    checker = lean.with_name("leanchecker")
    source = (ROOT/"proofs/Shifts.lean").read_text()
    names = re.findall(r"^theorem (\w+)", source, re.M)
    constructive = {"logical_right", "divides"}
    bitvec = {"count", "arithmetic_right", "logical_signed", "product", "undo_exact",
              "undo_iff_fits", "checked_iff"}
    if set(names) != constructive | bitvec or len(names) != 9:
        raise AssertionError(names)
    (work/"Shifts.lean").write_text(source+"\n"+"".join(f"#print axioms Shifts.{n}\n" for n in names))
    env = dict(os.environ, LEAN_PATH=str(work))
    log = subprocess.check_output([lean, "-t0", "-j1", "-DwarningAsError=true", "-o", "Shifts.olean",
                                   "Shifts.lean"], cwd=work, env=env, text=True, timeout=60)
    for name in names:
        match = re.findall(r"^'Shifts\."+name+r"' (?:does not depend on any axioms|depends on axioms: \[([^]]*)\])$",
                           log, re.M)
        expected = {"propext"} if name in constructive else {"propext", "Classical.choice", "Quot.sound"}
        if len(match) != 1 or set(match[0].split(", ")) != expected:
            raise AssertionError((name, match))
    run = subprocess.run([checker, "-v", "Shifts"], check=True, cwd=work, env=env, timeout=60, capture_output=True)
    if b"replaying Shifts" not in run.stdout+run.stderr:
        raise AssertionError("missing checker replay")
    print(len(names), "shift theorems replayed")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        replay(Path(tmp))
        check_backend(Path(tmp), "x86_64", [])
        check_backend(Path(tmp), "aarch64", ["qemu-aarch64-static"])
