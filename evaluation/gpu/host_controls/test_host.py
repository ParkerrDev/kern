"""CPU-only host ABI regression controls. Never invoke a physical GPU."""
import os
from pathlib import Path
import platform
import re
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import native
import trial as t

# Local hidden definitions bind only within the disposable test library.
# The actual distributed executable is never linked or loaded here.
ENTRY = """
.intel_syntax noprefix
.bss
.balign 8
.Ltable: .skip 512
.text
.global abi_slots
abi_slots:
    lea rax, [rip+.Ltable]
    ret
.global abi_invoke
abi_invoke:
    sub rsp, 40
    mov [rsp], rdi
    mov qword ptr [rsp+8], 0
    mov [rsp+16], rsi
    mov [rsp+24], rdx
    mov qword ptr [rsp+32], 0
    jmp _start
"""


def prepare(out):
    def tool(*args):
        return subprocess.check_output(args, cwd=out, timeout=60, text=True)
    tool("as", "--64", native.SOURCE / "host.s", "-o", "host.o")
    names = [row.split()[1] for row in tool("nm", "-u", "host.o").splitlines()
             if row.split()[1].startswith("cu")]
    t.require(0 < len(names) <= 64 and all(re.fullmatch(r"cu\w+", n) for n in names),
              "unexpected driver interface")
    (out / "names").write_text("\n".join(names) + "\n")
    code = ENTRY
    for i, name in enumerate(names):
        code += f".global {name}\n.hidden {name}\n{name}:\n    jmp [rip+.Ltable+{8*i}]\n"
    code += '.section .note.GNU-stack,"",@progbits\n'
    (out / "private.s").write_text(code)
    tool("as", "--64", "private.s", "-o", "private.o")
    tool("ld", "-shared", "-Bsymbolic", "-z", "defs", "-z", "now", "-z", "noexecstack",
         "-z", "text", "-o", "controls.so", "host.o", "private.o", "-lc")
    needed = re.findall(r"\(NEEDED\).*\[(.*)\]", tool("readelf", "-dW", "controls.so"))
    t.require(needed == ["libc.so.6"], "unexpected test library dependency")
    t.require(" cu" not in tool("nm", "-D", "controls.so"), "driver symbol escaped test library")
    # The model treats these cubins as opaque module payloads. No driver
    # sees them. Both are assembled here to test real image layouts.
    tool("as", "--64", native.SOURCE / "add-sm89.s", "-o", "direct.o")
    tool("objcopy", "-O", "binary", "-j", ".rodata", "direct.o", "direct.cubin")
    tool("ptxas", "-arch=sm_89", native.SOURCE / "kernels.ptx", "-o", "device.cubin")


def invoke(out, data, image="device", fault="", status=0, released=True):
    command = [sys.executable, "-B", HERE / "callbacks.py", image + ".cubin"]
    if image == "direct":
        command.append("direct")
    env = dict(os.environ, KERN_HOST_CONTROL="CPU_ONLY", FAULT=fault, OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
    p = subprocess.run(command, input=data, cwd=out, env=env, capture_output=True, timeout=30)
    t.require(p.returncode == status, f"control exit {p.returncode}: {p.stderr!r}")
    t.require((b"CPU_ONLY released\n" in p.stderr) == released, "unexpected resource lifetime")
    return p


def schedule(row):
    op = t.OPS[row["operation"]]
    n = row["elements"]
    depth = 1 if n <= 256 else 2 if n <= 65536 else 3
    scan = "3" * depth + "4" * (depth-1)
    return {1: "1", 2: "2"*depth, 3: scan, 4: "5", 5: "1"+scan, 6: "5555"}[op]


def positive(out):
    matrix = t.build_oracle(out)
    rows = [t.fixture(c, out, matrix) for c in t.cases()]
    cases = {"device": [r for r in rows if r["comparison"] == "cuda_cpp"],
             "direct": [r for r in rows if r["case_id"] == "BS-GPU-0014"]}
    t.require([len(r) for r in cases.values()] == [15, 1], "changed public fixtures")
    for name, selected in cases.items():
        p = invoke(out, native.stream(out, selected), name)
        native.check_results(out, (out / (name + ".cubin")).read_bytes(), p.stdout, selected)
        launches = re.findall(r"CPU_ONLY launches ([1-5]+)", p.stderr.decode())
        t.require(launches == [schedule(row) for row in selected], "incorrect launch order")
    print("CPU-only ABI controls matched 15 multi-kernel fixtures and one direct fixture")


def packet(*values):
    return b"".join(struct.pack("<I", x & 0xffffffff) for x in values)


def negative(out):
    cases = [(), (0,), (21,), (1,), (1, 0, 1), (1, 7, 1), (1, 3, 0),
             (1, 2, 1048577), (1, 1, 1, 1), (1, 1, 1, 0, 16), (1, 3, 1, -17),
             (1, 4, 1, 1, 1), (1, 6, 1, 1, 1), (1, 1, 1, 1, 2, 7)]
    for i, values in enumerate(cases):
        p = invoke(out, packet(*values), status=1)
        if i < len(cases) - 1:
            t.require(not re.search(rb"CPU_ONLY launches [1-5]", p.stderr), "invalid launch")
    p = invoke(out, packet(1, 2, 1, 1), "direct", status=1)
    t.require(b"invalid input" in p.stderr, "direct mode accepted a reduction")

    good = packet(1, 1, 1, 1, 2)
    faults = ["arch", "headroom", "load", "allocation", "binary", "launch", "sync",
              "free", "unload", "release"]
    for fault in faults:
        invoke(out, good, fault=fault, status=1, released=fault != "arch")

    real = (out / "direct.cubin").read_bytes()
    broken = [b"", bytes(64), real[:100], real + bytes(1 << 20)]
    for pos in (0, 4, 18, 32, 40, 49, 52, 54, 58, 62):
        modified = bytearray(real)
        modified[pos] = 255
        broken.append(modified)
    for blob in broken:
        (out / "bad.cubin").write_bytes(blob)
        p = invoke(out, b"", "bad", status=1, released=False)
        t.require(b"CPU_ONLY entered" not in p.stderr and not p.stdout, "driver saw invalid ELF")
    print(f"CPU-only rejection controls covered {len(cases)+1} bad streams, "
          f"{len(faults)} driver errors and {len(broken)} invalid images")


def main():
    t.require(platform.system() == "Linux" and platform.machine() == "x86_64",
              "requires Linux x86-64")
    with tempfile.TemporaryDirectory(prefix="kern-host-abi-") as tmp:
        out = Path(tmp)
        prepare(out)
        positive(out)
        negative(out)
    print("No physical device, kernel execution, acceptance result or score")


if __name__ == "__main__":
    main()
