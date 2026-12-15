"""Compare emitted byte scans with the tested helpers at protected page boundaries."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from call_registers import replay_model
from loop_registers import ROOT, require

TASK = """task {
    buf data[20480];
    proc main() {
        data[20479]=255;
        let n=countbyte(data,0,20480,0);
        let p=findbytes(data,0,20480,data,20410,70);
        if p!=20410 || n!=20479 { return 1; }
        return 0;
    }
}"""

ENTRY = """.intel_syntax noprefix
.global _start,protect,occurrences,search
_start:
    call check
    mov edi,eax
    mov eax,60
    syscall
protect:
    mov eax,10
    syscall
    ret
occurrences:
    mov rax,r9
    .incbin "countbyte.bin"
search:
    mov r10,[rsp+8]
    mov r11,[rsp+16]
    mov rax,[rsp+24]
    .incbin "findbytes.bin"
"""


def check(work):
    replay_model(work, "WideScan", {
        "propext, Quot.sound": "progress lane stripe remainder loads necessary short skip rebase triple_bounds triple_clear",
    })

    def run(*args):
        subprocess.run(args, cwd=work, check=True, timeout=30)

    def task(name, text, *flags):
        (work/"test.kn").write_text(text)
        run(ROOT/"kern", "build", "test.kn", "--io", *flags, "-o", name)
        run("./"+name)
        return (work/name).read_bytes()

    optimized = task("fast", TASK, "--opt")
    plain = task("plain", TASK)
    full = task("full", TASK.replace("20480];", "536870904];"), "--opt")
    code = (ROOT/"native/task/runtime.s").read_text()
    header = ".intel_syntax noprefix\n" + code[code.index(".macro tx_byte_range"):code.index("tx_findbyte:")]
    header += code[code.index(".macro tx_wide_gate"):code.index("tx_wide_countbyte:")]
    for helper in ("countbyte","findbytes"):
        body = code[code.index("tx_wide_"+helper+":"):code.index("tx_"+helper+"_end:")]
        (work/"body.s").write_text(header+body)
        run("as", "--64", "body.s", "-o", "body.o")
        run("objcopy", "-O", "binary", "-j", ".text", "body.o", helper+".bin")
        raw = (work/(helper+".bin")).read_bytes()
        require(optimized.count(raw)==1 and raw not in plain and raw not in full, helper)
    (work/"entry.s").write_text(ENTRY)
    run("as", "--64", "entry.s", "-o", "entry.o")
    run("clang", "-ffreestanding", "-fno-stack-protector", "-O2", "-Wall", "-Wextra", "-Werror",
        "-c", ROOT/"tests/wide_scan.c", "-o", "check.o")
    run("ld", "-static", "-z", "noexecstack", "entry.o", "check.o", "-o", "guard")
    emulator = shutil.which("qemu-x86_64-static") or "qemu-x86_64"
    for cpu, expected in ((None,(101,102)), ("qemu64,avx=off",(101,)), ("max,avx2=off",(101,)), ("max",(102,))):
        prefix = [emulator,"-cpu",cpu] if cpu else []
        result = subprocess.run([*prefix,"./guard"], cwd=work, timeout=45)
        require(result.returncode in expected, (cpu,result.returncode))
        run(*prefix,"./fast")
        print(cpu or "host", "protected count and substring scans passed", result.returncode-100, flush=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        check(Path(folder))
