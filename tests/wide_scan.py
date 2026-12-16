"""Compare emitted byte scans with the tested helpers at protected page boundaries."""
from pathlib import Path
import shutil
import subprocess
import tempfile

from arm_templates import template_blocks
from call_registers import replay_model
from loop_registers import ROOT, require

TASK = """task {
    buf data[20480];
    proc main() {
        data[20479]=255;
        let n=countbyte(data,0,20480,0);
        let p=findbytes(data,0,20480,data,20410,70);
        if p!=20410 || n!=20479 { return 1; }
        if findpair(data,0,20480,55,0,223,223)!=20424 { return 2; }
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


PAIR = {
    "x86_64": ENTRY[:ENTRY.index("occurrences:")].replace(",occurrences,search", ",pair") + """
pair:
    mov r10,[rsp+8]
    mov r11,[rsp+16]
    mov rax,[rsp+24]
    .incbin "pair.bin"
""",
    "aarch64": """.text
.global _start,protect,pair
_start:
    bl check
    mov x8,#93
    svc #0
protect:
    mov x8,#226
    svc #0
    ret
pair:
    .incbin "pair.bin"
""",
}


def pairs(work, run, blobs):
    for label, raw in blobs.items():
        arch = "aarch64" if label == "arm" else "x86_64"
        target = "--target="+arch+"-linux-gnu"
        (work/"pair.bin").write_bytes(raw)
        (work/"pair.s").write_text(PAIR[arch])
        run("clang",target,"-c","pair.s","-o","pair.o")
        run("clang",target,"-ffreestanding","-fno-stack-protector","-O2","-Wall","-Wextra","-Werror",
            "-c",ROOT/"tests/pair.c","-o","pair_test.o")
        run("ld.lld","--threads=1","-static","-z","noexecstack","pair.o","pair_test.o","-o","guard_pair")
        if arch == "aarch64":
            run("qemu-aarch64-static","./guard_pair")
        else:
            run("./guard_pair")
            emulator = shutil.which("qemu-x86_64-static") or "qemu-x86_64"
            for cpu in ("qemu64,avx=off", "max,avx2=off", "max"):
                run(emulator,"-cpu",cpu,"./guard_pair")
        print(label, "masked pair scans passed protected pages and 256 masks", flush=True)


def pair_arguments(work):
    args = "0,0,0,0,0,0"
    task = "task {buf a[32];proc main(){return findpair(a,"+args+");}}"
    stream = "task {buf input[16];proc chunk(n){return findpair(input,0,n,1,0,0,255);} proc main(){return 0;}}"

    def build(source, *flags):
        (work/"args.kn").write_text(source)
        return subprocess.run([ROOT/"kern-cross", "build", "args.kn", "--io", *flags, "-o", "args"],
                              cwd=work, capture_output=True, timeout=20)

    result = build(stream, "--target", "wasm32", "--stream", "--chunks")
    require(result.returncode and b"E09 findpair requires a native target" in result.stderr, "wasm pair")
    for arch, runner in (("x86_64", []), ("aarch64", ["qemu-aarch64-static"])):
        flags = ("--target", arch, "--opt", "--no-solver")
        bad = build(task.replace(args, "0,0,1,2,3,true"), *flags)
        require(bad.returncode and b"E10" in bad.stderr, "noninteger mask")
        for invalid in ("-1,0,0,0,0,0", "32,1,1,0,0,0", "0,0,-1,0,0,0",
                        "0,0,0,-1,0,0", "0,0,0,0,256,0", "0,0,0,0,0,256"):
            built = build(task.replace(args, invalid), *flags)
            require(built.returncode == 0, built.stderr)
            run = subprocess.run([*runner, "./args"], cwd=work, capture_output=True, timeout=20)
            require(run.returncode == 2 and b"task failed" in run.stderr, (arch, invalid))


def check(work):
    replay_model(work, "WideScan", {
        "propext, Quot.sound": "progress lane stripe remainder loads necessary short skip finalWindow overlap prefixBounds prefixMatch rebase triple_bounds triple_clear pair_advance",
        "": "pair_bounds",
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
    bounds = code[code.index(".macro tx_pair_bounds"):code.index("tx_wide_findpair:")]
    blobs = {}
    for label, start in (("wide","tx_wide_findpair:"), ("plain","\ntx_findpair:")):
        body = code[code.index(start):code.index("tx_findpair_end:")]
        (work/"body.s").write_text(header+bounds+body)
        run("as","--64","body.s","-o","body.o")
        run("objcopy","-O","binary","-j",".text","body.o","pair.bin")
        blobs[label] = (work/"pair.bin").read_bytes()
    require(blobs["wide"] in optimized and blobs["wide"] not in full, "wide pair scan")
    require(blobs["plain"] in plain and blobs["plain"] in full, "plain pair scan")
    blobs["arm"] = template_blocks(work, ["TFINDPAIR"])["TFINDPAIR"]
    run(ROOT/"kern-cross","build","test.kn","--io","--target","aarch64","-o","arm")
    require(blobs["arm"] in (work/"arm").read_bytes(), "arm pair scan")
    run("qemu-aarch64-static","./arm")
    pairs(work, run, blobs)
    pair_arguments(work)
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
