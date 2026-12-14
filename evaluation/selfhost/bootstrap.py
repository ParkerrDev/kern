"""Bootstrap an alternative x86 selection pass without editing the trusted compiler."""
import argparse
from itertools import product
from pathlib import Path
import subprocess
import tempfile

from synthesis import data as kn, lab
from synthesis.policy import change

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE, SPEC = HERE/"select.kn", HERE/"select.spec.kn"


def table(compiler, folder):
    exe = folder/"decision"
    kn.run(compiler, "build", SOURCE, "--spec", SPEC, "-o", exe)
    values = []
    for op, a, b in product(range(144, 160), range(2), range(2)):
        value = int(kn.run(exe, str(op), str(a), str(b)))
        wanted = 0
        if op in (148, 149, 156, 157, 158, 159):
            flag = int(bool(a or b))
            wanted = ((op-80) ^ flag)*2+flag
        kn.require(value == wanted, "unexpected comparison encoding")
        values.append(value)
    return bytes(values)


def lower(values):
    source = (ROOT/"src/expr.s").read_text()
    start = source.index("    mov eax,edx", source.index("select_word:"))
    end = source.index(".Lselect_args:", start)
    source = change(source, source[start:end], """    sub edx,144
    cmp edx,16
    jae .Lkeep_scalar_if
""")
    start = source.index("    cmp r10,r8", source.index("    # Swapping arms"))
    end = source.index(".Lemit_select:", start)
    source = change(source, source[start:end], """    xor eax,eax
    xor ecx,ecx
    cmp r10,r8
    sete al
    cmp r11,r9
    sete cl
    lea eax,[rcx+rax*2]
    movzx edx,byte ptr [.Lselect_policy+rdx*4+rax]
    test edx,edx
    jz .Lkeep_scalar_if
    shr edx,1
    jnc .Lemit_select
    xchg r10,r11
""")
    source = change(source, "2:  sub dl,0x50                        # SETcc to CMOVcc", "2:")
    source += "\n.pushsection .rodata\n.Lselect_policy:\n.byte "+",".join(map(str, values))
    source += "\n.popsection\n"
    return change((ROOT/"src/kern.s").read_text(), '.include "src/expr.s"', source)


def bootstrap(out):
    out.mkdir()
    solver = ROOT/".venv"
    if solver.is_dir():
        (out/".venv").symlink_to(solver, target_is_directory=True)
    stage = kn.KERN
    data = lab.fingerprint("stage0", stage.read_bytes())
    for name in ("stage1", "stage2"):
        values = table(stage, out)
        source = out/(name+".s")
        source.write_text(lower(values))
        obj = out/"compiler.o"
        kn.run("as", "--64", source, "-o", obj)
        stage = out/name
        kn.run("ld", "-z", "noexecstack", obj, "-o", stage)
        data += lab.fingerprint(name, stage.read_bytes())
    kn.require((out/"stage1").read_bytes() == stage.read_bytes(), "bootstrap changed stage two")
    kn.require(table(stage, out) == values, "decision table changed")
    (out/"kern").symlink_to("stage2")
    data += kn.vector("decisions", values)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"broken.kn"
        path.write_text(SOURCE.read_text().replace("cc=op-80", "cc=op-81"))
        control = subprocess.run([kn.KERN, "check", path, "--spec", SPEC], capture_output=True)
        kn.require(control.returncode == 1 and b"E34" in control.stderr, "bad decision survived")
        cases = 0
        for op, left, right in product(("==", "!=", "<", "<=", ">", ">="), ("x", "y", "0"),
                                       ("x", "y", "-3")):
            path.write_text(f"fn main(x,y) = if x{op}y {{ {left} }} else {{ {right} }}\n")
            compare(path, out, stage)
            cases += 1
        for filename in ("clamp.kn", "sensors.kn", "sum.kn", "prices.kn", "vote-bits.kn"):
            compare(ROOT/"examples"/filename, out, stage)
            cases += 1
        compare(lab.HERE/"engine.kn", out, stage, "--io", "--opt")
        cases += 1
    data += kn.record("bootstrap", dict(entries=len(values), identical=cases, fixed=1, rejected=1))
    (out/"results.kn").write_text(data)
    kn.run(kn.KERN, "check", out/"results.kn", "--no-solver")
    print("identical compiler images at stages 1 and 2,", cases, "identical programs")


def compare(source, out, stage, *flags):
    for compiler, name in [(kn.KERN, "before"), (stage, "after")]:
        kn.run(compiler, "build", source, *flags, "-o", out/name)
    kn.require((out/"before").read_bytes() == (out/"after").read_bytes(),
               f"compiler disagreement on {source}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    bootstrap(p.parse_args().output.resolve())
