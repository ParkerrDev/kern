"""Replay local conditional proofs, compare build products and run signed inputs."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ("--order", "--no-solver")
LO, HI = -(1 << 63), (1 << 63)-1
WASM = """
const moduleBytes = require('node:fs').readFileSync(process.argv[1])
const {main} = new WebAssembly.Instance(new WebAssembly.Module(moduleBytes)).exports
console.log(main(...process.argv.slice(2).map(BigInt)).toString())
"""


def fold(op, names):
    result = names[0]
    for name in names[1:]:
        result = f"{op}({result},{name})"
    return result


def program(n, op, relation, mutate):
    names = "abcdefgh"[:n]
    args = ",".join(names)
    tail = fold(op, names[2:])
    if mutate:
        other = "max" if op == "min" else "min"
        tail = tail.replace(f"{op}(c,d)", f"{other}(c,d)")
    first = (op == "min") == (relation in ("<", "<="))
    yes, no = ("a", "b") if first else ("b", "a")
    if relation == "==":
        yes, no = "a", f"{op}(a,b)"
    if relation == "!=":
        yes, no = f"{op}(a,b)", "a"
    choice = f"if a{relation}b {{{op}({yes},{tail})}}else{{{op}({no},{tail})}}"
    return (f"fn main({args})={choice}\n"
            f"law same({args})=main({args})=={fold(op, names)}\n")


def check(tool, src, local, mutated):
    flags = LOCAL if local else ()
    p = subprocess.run([tool, "check", src, *flags], cwd=ROOT, capture_output=True, timeout=15)
    if p.returncode == 0 and not mutated:
        return "proved"
    error = b"E47" if local else b"E34"
    if p.returncode != 1 or error not in p.stderr or not (local or mutated):
        raise ValueError((src.read_text(), tool, flags, p))
    return error.decode()


def build(tool, src, target, flags):
    opts = ["--target", target, *flags]
    script = subprocess.check_output([tool, "smt", src, *opts], cwd=ROOT, timeout=15)
    if b"(check-sat)" not in script:
        raise ValueError("missing proof obligation")
    out = src.with_suffix(".out")
    out.unlink(missing_ok=True)
    subprocess.run([tool, "build", src, *opts, "-o", out], cwd=ROOT, check=True,
                   capture_output=True, timeout=15)
    return script, out.read_bytes()


def run(out, target, n, op):
    prefix = {"wasm32": ["node", "-e", WASM], "aarch64": ["qemu-aarch64-static"],
              "x86_64": []}[target]
    cases = [[LO, HI], [HI, LO], [0, 0], [-3, -3], [7, -2], [-2, 7]]
    for i, pair in enumerate(cases):
        args = pair + ([3, -5, LO, HI, 9, -1] if i >= 3 else [0]*6)[:n-2]
        expected = min(args) if op == "min" else max(args)
        got = subprocess.check_output([*prefix, out, *map(str, args)], timeout=10)
        if got != f"{expected}\n".encode():
            raise ValueError((target, args, expected, got))


def replay(previous, current, src):
    old_hash = sha256(previous.read_bytes()).hexdigest()
    new_hash = sha256(current.read_bytes()).hexdigest()
    if old_hash == new_hash:
        raise ValueError("the two compiler images must differ")
    print("previous", old_hash)
    print("current", new_hash)
    counts = Counter()
    for n in range(4, 9):
        for op in ("min", "max"):
            for rel in ("<", "<=", ">", ">=", "==", "!="):
                for mutated in (True, False):
                    src.write_text(program(n, op, rel, mutated))
                    check(previous, src, False, mutated)
                    for label, tool in (("previous", previous), ("current", current)):
                        answer = check(tool, src, True, mutated)
                        counts[label, "mutated" if mutated else "valid", answer] += 1
                for target in ("x86_64", "aarch64", "wasm32"):
                    before = build(previous, src, target, ())
                    after = build(current, src, target, LOCAL)
                    if before != after:
                        raise ValueError((n, op, rel, target, "script or image changed"))
                    run(src.with_suffix(".out"), target, n, op)
                    print(n, op, rel, target, sha256(after[1]).hexdigest(), flush=True)
    for key, value in sorted(counts.items()):
        print(*key, value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="previous kern-cross binary")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        replay(args.previous.resolve(), ROOT/"kern-cross", Path(tmp)/"choice.metl")
