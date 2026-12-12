"""Exercise the standalone task I/O bytes on Linux. No acceptance scoring."""
import argparse
import fcntl
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
TOOLS = {
    "x86_64": (["as", "--64"], ["ld", "-m", "elf_x86_64"]),
    "aarch64": (["llvm-mc", "-triple=aarch64-linux-gnu", "-filetype=obj"],
                ["ld.lld", "-m", "aarch64elf"]),
}
if platform.machine() != "x86_64":
    TOOLS["x86_64"] = (["llvm-mc", "-triple=x86_64-linux-gnu", "-filetype=obj"],
                       ["ld.lld", "-m", "elf_x86_64"])
ENTRIES = ("argc", "arg", "open", "read", "write", "close", "number", "byte", "ignorepipe")
PATH = b"io\xff"
LONG_PATH = b"." + b"/" * 4091 + PATH
ARGS = [PATH, b"", b"old", PATH + b"Z", LONG_PATH]
B = "buffer"
FD = "saved_fd"


def tool(cwd, *argv):
    return subprocess.check_output(argv, cwd=cwd, timeout=15, text=True,
                                   env=dict(os.environ, LC_ALL="C"))


def extract(directory, arch):
    assembler, _ = TOOLS[arch]
    source = ROOT / "native" / "task" / f"io-{arch}.s"
    tool(directory, *assembler, source, "-o", "io.o")
    if "There are no relocations" not in tool(directory, "readelf", "-rW", "io.o"):
        raise AssertionError("unexpected relocation in task runtime")
    tool(directory, "llvm-objcopy", "-O", "binary", "-j", ".text", "io.o", "io.bin")
    blob = (directory / "io.bin").read_bytes()
    offsets = struct.unpack_from("<9i", blob)
    if len(set(offsets)) != len(ENTRIES) or not all(36 <= i < len(blob) for i in offsets):
        raise AssertionError(f"invalid I/O table {offsets}")
    if arch == "aarch64" and any(i % 4 for i in offsets):
        raise AssertionError("unaligned entry point")
    symbols = {fields[-1]: int(fields[1], 16)
               for line in tool(directory, "readelf", "-sW", "io.o").splitlines()
               if len(fields := line.split()) == 8 and fields[-1] in ("io_begin", "io_end")}
    if symbols != {"io_begin": 0, "io_end": len(blob)}:
        raise AssertionError(f"incorrect blob limits {symbols}")
    return len(blob)


def controls():
    yield "ignorepipe", (), 0
    yield "argc", (), len(ARGS) + 1
    yield "arg", (-1, B, 3), -22
    yield "arg", (len(ARGS) + 1, B, 3), -22
    yield "arg", (1, B, -1), -22
    yield "arg", (1, -2, 3), -22
    yield "arg", (4, B, 4), 4
    yield "arg", (3, B, 2), -7
    yield "arg", (2, B, 0), 0
    yield "arg", (1, B, 3), 3
    yield "write", (1, B, 4, 0, 4), 4
    for cap, length, error in [(4, 0, -22), (4, -1, -22), (2, 3, -22),
                               (-1, 3, -22), (4096, 4096, -36), (4, 4, -2)]:
        yield "open", (B, cap, length), error
    yield "open", (-2, 4, 3), -22
    yield "open", (B, 4, 3), FD
    yield "getfd", (), 1  # fcntl(F_GETFD) checks FD_CLOEXEC
    yield "write", (FD, B, 4, 0, 4), -9
    yield "write", (1, B, 4, 0, 4), 4
    for op, fd in [("read", FD), ("write", 1)]:
        for cap, offset, length in [(4, 1, 4), (4, 5, 0), (4, -1, 1),
                                    (4, 1, -1), (-1, 0, 1), (4, 2**63 - 1, 1)]:
            yield op, (fd, B, cap, offset, length), -22
        yield op, (fd, -2, 4, 0, 1), -22
        yield op, (fd, B, 4, 4, 0), 0
        yield op, (2**32 + 1, B, 4, 0, 1), -9
    yield "read", (FD, B, 8, 1, 7), 3
    yield "read", (FD, B, 8, 0, 8), 0
    yield "open", (B, 4, 4), -22
    yield "write", (1, B, 4, 0, 4), 4
    yield "close", (FD,), 0
    yield "close", (FD,), -9
    yield "close", (2**32 + 1,), -9
    yield "arg", (5, B, 4095), 4095
    yield "open", (B, 4095, 4095), FD
    yield "close", (FD,), 0
    yield "read", (0, B, 9, 4, 5), 5
    yield "write", (1, B, 9, 4, 5), 5
    yield "byte", (1, 256), -22
    yield "byte", (1, -1), -22
    yield "byte", (1, 0), 1
    yield "byte", (1, 255), 1
    for value in (0, -1, -(2**63), 2**63 - 1):
        yield "number", (1, value), len(str(value))
        yield "byte", (1, 10), 1


def load(arm, index, value):
    reg = f"x{index}" if arm else ("rdi", "rsi", "rdx", "rcx", "r8")[index]
    if value == B:
        return (f"adrp {reg}, buffer\nadd {reg}, {reg}, :lo12:buffer" if arm
                else f"lea {reg}, [rip+buffer]")
    if value == FD:
        value = "x19" if arm else "r12"
    elif arm:
        return f"mov {reg}, #{value & 65535}\n" + "\n".join(
            f"movk {reg}, #{(value >> shift) & 65535}, lsl #{shift}"
            for shift in (16, 32, 48) if (value >> shift) & 65535)
    return f"mov {reg}, {value}"


def invoke(arm, name):
    if name == "getfd":
        return ("mov x0, x19\nmov x1, #1\nmov x8, #25\nsvc #0" if arm else
                "mov edi, r12d\nmov esi, 1\nmov eax, 72\nsyscall")
    pos = ENTRIES.index(name) * 4
    return (f"adr x16, table\nldrsw x17, [x16, #{pos}]\nadd x16, x16, x17\nblr x16"
            if arm else
            f"lea r11, [rip+table]\nmovsxd rax, dword ptr [r11+{pos}]\nadd rax, r11\ncall rax")


def probe(directory, arch, cases, size=4096):
    """Link a standalone caller to the extracted table at a new address."""
    arm = arch == "aarch64"
    keep = ("x20", "x21", "x22", "x23", "x24", "x25", "x26", "x28", "x29") if arm else (
        "rbx", "rbp", "r13", "r15")
    lines = ["" if arm else ".intel_syntax noprefix", ".text", ".global _start", "_start:",
             "mov x27, sp" if arm else "mov r14, rsp"]
    lines.extend(f"mov {reg}, {n}" for n, reg in enumerate(keep, 11))
    fails = []
    for index, (name, args, want) in enumerate(cases, 1):
        lines.extend(load(arm, i, arg) for i, arg in enumerate(args))
        lines.append(invoke(arm, name))
        if want == FD:
            lines.append(f"tbnz x0, #63, fail{index}\nmov x19, x0" if arm else
                         f"test rax, rax\njs fail{index}\nmov r12, rax")
        elif arm:
            op = "cmn" if want < 0 else "cmp"
            lines.append(f"{op} x0, #{abs(want)}\nb.ne fail{index}")
        else:
            lines.append(f"cmp rax, {want}\njne fail{index}")
        fails.append(f"fail{index}:\nmov x0, #{index}\nb finish" if arm else
                     f"fail{index}:\nmov edi, {index}\njmp finish")
    mismatch = "b.ne corrupt" if arm else "jne corrupt"
    lines += ["cmp sp, x27" if arm else "cmp rsp, r14", mismatch]
    for n, reg in enumerate(keep, 11):
        lines += [f"cmp {reg}, {n}", mismatch]
    lines += ["mov x0, #0\nb finish" if arm else "xor edi, edi\njmp finish", *fails,
              "corrupt:", "mov x0, #255" if arm else "mov edi, 255", "finish:",
              "mov x8, #93\nsvc #0" if arm else "mov eax, 60\nsyscall",
              '.balign 4\ntable:\n.incbin "io.bin"', f".bss\nbuffer:\n.skip {size}"]
    (directory / "probe.s").write_text("\n".join(lines) + "\n")
    assembler, linker = TOOLS[arch]
    tool(directory, *assembler, "probe.s", "-o", "probe.o")
    tool(directory, *linker, "-z", "noexecstack", "-o", "probe", "probe.o")


def run(directory, runner, cases, out=subprocess.PIPE):
    result = subprocess.run([*runner, "./probe", *ARGS], cwd=directory, input=b"stdin",
                            stdout=out, stderr=subprocess.PIPE, timeout=10)
    code = result.returncode
    if code:
        reason = cases[code - 1] if 0 < code <= len(cases) else (
            "preserved registers changed" if code == 255 else "abnormal termination")
        raise AssertionError(f"exit {code} at {reason}, stderr={result.stderr!r}")
    return result.stdout


def exercise(directory, arch, runner):
    length = extract(directory, arch)
    (directory / os.fsdecode(PATH)).write_bytes(b"\0A\xfe")
    cases = list(controls())
    probe(directory, arch, cases)
    got = run(directory, runner, cases)
    expected = (b"io\xffZio\xffZi\0A\xfestdin\0\xff"
                b"0\n-1\n-9223372036854775808\n9223372036854775807\n")
    if got != expected:
        raise AssertionError(f"output mismatch {got!r}")

    broken = [("ignorepipe", (), 0), ("byte", (1, 65), -32),
              ("number", (1, -5), -32), ("write", (1, B, 4, 0, 4), -32)]
    probe(directory, arch, broken)
    read, write = os.pipe()
    os.close(read)
    with os.fdopen(write, "wb") as out:
        run(directory, runner, broken, out)

    # One byte more than capacity forces a positive short write then EAGAIN.
    read, write = os.pipe()
    with os.fdopen(read, "rb") as inp, os.fdopen(write, "wb") as out:
        cap = fcntl.fcntl(write, fcntl.F_GETPIPE_SZ)
        os.set_blocking(write, False)
        partial = [("write", (1, B, cap + 1, 0, cap + 1), -11)]
        probe(directory, arch, partial, cap + 1)
        run(directory, runner, partial, out)
        out.close()
        if inp.read() != bytes(cap):
            raise AssertionError("unexpected partial write")
    print(f"{arch} ({runner[0] if runner else 'native'}), {length} bytes, "
          f"{len(cases) + len(broken) + len(partial)} checks, output and ABI controls passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TOOLS)
    args = parser.parse_args()
    for arch in [args.target] if args.target else TOOLS:
        runner = []
        if platform.machine() != arch:
            emulator = shutil.which(f"qemu-{arch}-static") or shutil.which(f"qemu-{arch}")
            if not emulator:
                parser.error(f"need qemu-{arch} for cross execution")
            runner.append(emulator)
        with tempfile.TemporaryDirectory() as temp:
            exercise(Path(temp), arch, runner)


if __name__ == "__main__":
    main()
