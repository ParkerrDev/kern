"""Match the argument models to direct Linux images and exercise the shared host parser."""
from pathlib import Path
import random
import re
import subprocess

from native.desktop.build import compile_module, module_object, verify_linux_frame
from tools import lean_replay

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ("--order", "--no-solver")
LOW, HIGH = -(1 << 63), (1 << 63) - 1


def check_blocks(work, images):
    lean_replay.prepare(work, ("Decimal", "WordProof", "WordReplay", "WordStack", "LinuxArguments"))
    lines = ["import LinuxArguments", "open LinuxArguments"]
    for cpu, image in images.items():
        entry = int.from_bytes(image[24:32], "little")
        stub = image[entry:-4]
        if cpu == "x86_64":
            arch, code, branch = "x86", stub[142:247], 56  # JO after IMUL
        else:
            arch, code, branch = "arm", stub[88:232] + stub[332:352], 196 - 88  # B.HI after CMP
        changed = bytearray(code)
        changed[branch] ^= 1
        lines.append(f"example : expected .{arch} = {list(code)} := by decide +kernel")
        lines.append(f"example : expected .{arch} ≠ {list(changed)} := by decide +kernel")
    names = ["LinuxArguments." + name for name in ("parse_exact", "accepted", "rejected", "verified_call")]
    lines.extend(f"#print axioms {name}" for name in names)
    lean_replay.verify(work, "\n".join(lines), names)


def executables(work, source, rule, count):
    for cpu in ("x86_64", "aarch64"):
        exe = work / cpu
        module, arity, _ = compile_module(work, source, rule, cpu, FLAGS)
        if arity != count:
            raise AssertionError((cpu, arity, count))
        subprocess.run([ROOT / "kern-cross", "build", source, "--spec", rule, "--target", cpu,
                        *FLAGS, "-o", exe], check=True, timeout=20)
        verify_linux_frame(exe.read_bytes(), module, cpu)
        yield [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]
    # Link the portable macOS main to the same module through the Linux bridge.
    obj, arity = module_object(work, source, rule, "x86_64", "linux", FLAGS)
    host = work / "host"
    subprocess.run(["clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    f"-DKERN_ARITY={arity}", ROOT / "native/desktop/macos/host.c", obj,
                    "-o", host], check=True, timeout=20)
    yield [host]


def samples():
    yield from (b"", b"-", b"+1", b"--1", b" 1", b"1 ", b"0x1", b"-0", b"0",
                b"0"*1000 + b"71", b"-" + b"0"*1000 + str(-LOW).encode(),
                b"9"*1000, b"-" + b"9"*1000, b"000-2", b"1\n")
    for b in range(1, 256):  # NUL terminates an argument.
        yield b"1" + bytes([b]) + b"2"
    for sign in (b"", b"-"):
        for q in range(HIGH // 10 - 1, HIGH // 10 + 2):
            for digit in range(10):
                yield sign + str(10*q + digit).encode()
    rng = random.Random(17)
    for _ in range(64):
        yield str(rng.randint(LOW, HIGH)).encode()


def cases(count):
    if count == 0:
        yield (), 42
        yield (b"0",), None
    elif count == 1:
        yield (), None
        yield (b"0", b"0"), None
        for s in samples():
            value = int(s) if re.fullmatch(rb"-?[0-9]+", s) else None
            yield (s,), value if value is not None and LOW <= value <= HIGH else None
    else:
        for a, b, mask in ((LOW, HIGH, -1), (LOW, HIGH, 0), (-12, 34, 7), (7, -5, -8)):
            args = tuple(str(i).encode() for i in (a, b, mask))
            yield args, (a & mask) | (b & ~mask)
        yield (b"1", b"2"), None
        yield (b"1", b"2", b"3", b"4"), None
        for i in range(3):
            for bad in (b"", b"-", b"3a", str(LOW-1).encode(), str(HIGH+1).encode()):
                yield (b"1",)*i + (bad,) + (b"2",)*(2-i), None


def check_execution(work):
    for count, expr, law in ((0, "fn main() = 42", "spec() = out == 42"),
                             (1, "fn main(x) = x", "spec(x) = out == x"),
                             (3, None, None)):
        if count == 3:
            src, spec = ROOT / "examples/mask.kn", ROOT / "examples/specs/mask.kn"
        else:
            src, spec = work / "input.kn", work / "spec.kn"
            src.write_text(expr)
            spec.write_text(law)
        for command in executables(work, src, spec, count):
            for args, value in cases(count):
                result = subprocess.run([*command, *args], capture_output=True, timeout=5)
                want = (64, b"", b"") if value is None else (0, f"{value}\n".encode(), b"")
                got = result.returncode, result.stdout, result.stderr
                if got != want:
                    raise AssertionError((command, args, got, want))
