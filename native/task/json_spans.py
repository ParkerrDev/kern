"""Regenerate or check the self-contained JSON selectors and writers for both CPUs."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
FLAGS = ["-O3", "-S", "-fPIC", "-ffreestanding", "-fno-stack-protector", "-fno-asynchronous-unwind-tables",
         "-fno-unwind-tables", "-fno-jump-tables", "-fno-vectorize", "-fno-slp-vectorize",
         "-Wall", "-Wextra", "-Werror"]
DROP = (".file", ".globl", ".hidden", ".type", ".size", ".p2align", ".prefalign", ".ident",
        ".addrsig", ".intel_syntax", ".text")
X86 = """# Rebuild with python3 native/task/json_spans.py.
tx_json_{part}:
    push rbp
    mov rbp,rsp
    lea rdi,[rbp+16]
    and rsp,-16
    call .L{prefix}_kn_json_{part}
    leave
    ret 80
"""
ARM = """// Rebuild with python3 native/task/json_spans.py.
op_TJSON_{upper}:
    mov x0,x28
    add x28,x28,#80
    b .L{prefix}_kn_json_{part}
"""


def clean(text, arm, part):
    prefix = {"spans": "sp", "compact": "jc"}[part]
    lines = []
    for raw in text.splitlines():
        line = raw.split("//" if arm else "#", 1)[0].rstrip()
        if not line.strip() or line.split()[0] in DROP:
            continue
        if line.startswith("\t.section"):
            if "GNU-stack" not in line and ".rodata" not in line:
                raise ValueError(line)
            continue
        # The caller can place the x86 helper at any byte address.
        if not arm and "[rip" in line:
            if line.startswith("\tmovdqa\t"):
                line = line.replace("movdqa", "movdqu", 1)
            elif not line.startswith("\tlea\t"):
                raise ValueError("check alignment: " + line)
        lines.append(line)
    names = {line[:-1] for line in lines if line.endswith(":")}
    body = re.sub(r"(?<![\w.$])[a-zA-Z_.$][\w.$]*",
                  lambda m: f".L{prefix}_" + m[0].removeprefix(".L") if m[0] in names else m[0],
                  "\n".join(lines))
    entry = (ARM if arm else X86).format(prefix=prefix, part=part, upper=part.upper())
    return entry + body + ("\n.balign 4\n" if arm else f"\ntx_json_{part}_end:\n")


def build(work, arch, part):
    asm, obj = work/"part.s", work/"part.o"
    arm = arch == "aarch64"
    clang = ["clang", "--target=" + arch + "-linux-gnu"]
    flags = ["-mcmodel=tiny", "-mgeneral-regs-only"] if arm else ["-masm=intel"]
    subprocess.run([*clang, *FLAGS, *flags, HERE/f"json_{part}.c", "-o", asm], check=True)
    code = clean(asm.read_text(), arm, part)
    asm.write_text(("" if arm else ".intel_syntax noprefix\n") + ".text\n" + code)
    subprocess.run([*clang, "-c", asm, "-o", obj], check=True)
    rel = subprocess.check_output(["readelf", "-rW", obj], text=True, env={"LC_ALL": "C"})
    if "There are no relocations in this file." not in rel:
        raise ValueError(rel)
    return code


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    version = subprocess.check_output(["clang", "--version"], text=True).splitlines()[0]
    with tempfile.TemporaryDirectory() as folder:
        for arch in ("x86_64", "aarch64"):
            for part in ("spans", "compact"):
                target = HERE / f"json-{part}-{arch}.s"
                header = ("#" if arch == "x86_64" else "//") + " " + version
                if args.check and target.read_text().splitlines()[0] != header:
                    print(f"{arch} regeneration requires the recorded clang version, testing committed code")
                    continue
                body = header + "\n" + build(Path(folder), arch, part)
                if args.check:
                    if body != target.read_text():
                        raise SystemExit(f"Regenerate {target} and review the changes")
                else:
                    target.write_text(body)
