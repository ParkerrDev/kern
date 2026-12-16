"""Run the exact optimized adapters with protected memory on both targets."""
from pathlib import Path
import subprocess
import tempfile

from arm_templates import template_blocks
from call_registers import TARGETS, replay_model
from loop_registers import ROOT, TRAP, compile_pair, require

# The fourth C argument supplies the startup block. Preserve the saved
# register and link register across the call into the embedded adapter.
HARNESS = {
    "x86_64": """.intel_syntax noprefix
_start:
    call check
    mov edi,eax
    mov eax,60
    syscall
protect:
    mov eax,10
    syscall
    ret
scan:
    push r14
    mov r14,rcx
    call adapter
    pop r14
    ret
""",
    "aarch64": """
_start:
    bl check
    mov x8,#93
    svc #0
protect:
    mov x8,#226
    svc #0
    ret
scan:
    stp x27,x30,[sp,#-16]!
    mov x27,x3
    bl adapter
    ldp x27,x30,[sp],#16
    ret
""",
}


def boundary(work, arch, runner, image):
    arm = arch == "aarch64"
    clang = ["clang", "--target="+arch+"-linux-gnu", "-c"]

    def run(*args):
        subprocess.run(args, cwd=work, timeout=30, check=True)

    if arm:
        block = template_blocks(work,["TARGSCAN"])["TARGSCAN"]
        (work/"adapter.bin").write_bytes(block)
    else:
        code = (ROOT/"native/task/runtime.s").read_text()
        asm = code.split("tx_argscan:")[1].split("tx_argscan_end:")[0]
        (work/"adapter.s").write_text(".intel_syntax noprefix\n.text\n" + asm)
        run(*clang, "adapter.s", "-o", "adapter.o")
        run("llvm-objcopy", "-O", "binary", "-j", ".text", "adapter.o", "adapter.bin")
        block = (work/"adapter.bin").read_bytes()
    require(len(block) > 60 and image.count(block) == 1, (arch, "adapter binding"))
    (work/"entry.s").write_text(".text\n.global _start, scan, protect\n" + HARNESS[arch] +
                                'adapter:\n.incbin "adapter.bin"\n')
    run(*clang, "entry.s", "-o", "entry.o")
    run(*clang, "-ffreestanding", "-fno-stack-protector", "-O2", "-Wall", "-Werror",
        ROOT/"tests/arg_scan.c", "-o", "check.o")
    run("ld.lld", "-static", "-z", "noexecstack", "entry.o", "check.o", "-o", "check")
    run(*runner, "./check")
    print(arch, len(block), "adapter bytes, 9204 guarded calls passed")
    return block


def cli(work, arch, runner):
    # Force first use inside a skipped branch, then exercise both the
    # recoverable and ordinary handler at later, distinct call sites.
    src = """task { buf b[64];
      proc main(){
        if argc()==1 { return arg(0,b); }
        b[0]=72; b[63]=73;
        try let n=arg(1,b) else {
          let e=errno(); byte(1,b[0]); byte(1,b[63]); return e;
        }
        write(1,b,0,n);
        return arg(2,b);
      }
    }"""
    images = compile_pair(work, arch, src, profiles=True)
    block = boundary(work, arch, runner, images[-1].read_bytes())
    require(all(block not in p.read_bytes() for p in images[:-1]), "direct path changed")
    prev = work/"prior"
    subprocess.run([ROOT/"build/kern-stream","build",work/"program.kn","--io","--opt",
                    "--target",arch,"-o",prev], check=True, timeout=10)
    require(block not in prev.read_bytes(), "control also contains scanner")
    for n in (0,1,15,16,17,31,32,33,47,48,49,63,64,65,4096):
        arg = bytes(1+i*139%255 for i in range(n))
        for args, expect in [([arg,b"abc"], (3,arg,b"")), ([arg], (2,arg,TRAP))]:
            if n>64:
                expect = (7,b"HI",b"")
            for file in [*images,prev]:
                p = subprocess.run([*runner,file,*args],capture_output=True,timeout=10)
                require((p.returncode,p.stdout,p.stderr)==expect, (n,file,p,expect))
    control = compile_pair(work, arch, "task {proc main(){return argc();}}", profiles=True)
    require(block not in control[-1].read_bytes(), "unused adapter emitted")


def handlers(work, arch, runner):
    src = """task { buf b[32]; proc main(){
        b[0]=51; b[31]=52;
        try let n=arg(-1,b) else {
          let outer=errno();
          try let m=arg(1,b) else {
            number(1,outer);byte(1,44);number(1,errno());byte(1,44);
            byte(1,b[0]);byte(1,b[31]);return 4;
          }
          number(1,m);return errno();
        }
        return n;
    }}"""
    for file in compile_pair(work, arch, src, profiles=True):
        for args, reply, code in (([], b"22,22,34", 4), ([b"y"*33], b"22,7,34", 4),
                                  ([b"y"*32], b"32", 22)):
            run = subprocess.run([*runner,file,*args], timeout=10, capture_output=True)
            require((run.stdout,run.returncode,run.stderr)==(reply,code,b""), run)
    for statement, code in (
        ("try arg(1,b) else {return 1;}", "E78"),
        ("try let n=arg(1,b) else {number(1,errno());}", "E78"),
        ("try let n=arg(1,b) else {return n;}", "E17"),
        ("try let n=arg(1,b) else {return 1;} number(1,n);number(1,errno());", "E78"),
    ):
        path = work/"invalid.kn"
        path.write_text("task {buf b[8];proc main(){"+statement+"return 0;}}")
        for flags in ([],["--opt"]):
            run = subprocess.run([ROOT/"kern-cross","check",path,"--io","--target",arch,*flags],
                                 capture_output=True, timeout=10)
            require(run.returncode == 1 and code.encode() in run.stderr, (statement,run.stderr))
    text = (ROOT/"examples/argument.kn").read_text()
    for file in compile_pair(work, arch, text, profiles=True):
        for args, code, out, err in (([],2,b"",b"expected an argument\n"),
                ([b"a"*4097],2,b"",b"argument exceeds 4096 bytes\n"),
                ([b"b"*4096],0,b"b"*4096+b"\n",b"")):
            run = subprocess.run([*runner,file,*args],timeout=10,capture_output=True)
            require((run.returncode,run.stdout,run.stderr)==(code,out,err), run)


def encoding(work):
    # The stream body of a general word loop has both SIB forms.
    # The second source has no special base encoding. The first is R13.
    path = ROOT/"evaluation/distance/buffered.kn"
    images = compile_pair(work, "x86_64", path.read_text(), profiles=True)
    old = work/"before"
    subprocess.run([ROOT/"build/kern-stream","build",path,"--io","--opt","-o",old],
                   check=True,timeout=10)
    before, after = old.read_bytes(), images[-1].read_bytes()
    special = bytes.fromhex("4b8d7c2d00")
    full, short = bytes.fromhex("4b8d443600"), bytes.fromhex("4b8d0436")
    require(before.count(special) == after.count(special) == 2, "R13 needs a displacement")
    require(before.count(full) == 2 and not before.count(short), "wrong control")
    require(after.count(full) == after.count(short) == 1, "fast path displacement")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        replay_model(directory, "ArgScan", {
            "propext, Quot.sound": "hit miss page",
            "propext, Classical.choice, Quot.sound":
                "bounds suffix correct success failure untouched field_exact compact",
        })
        encoding(directory)
        for target, command in TARGETS:
            cli(directory, target, command)
            handlers(directory, target, command)
