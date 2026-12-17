"""Cross-check the checked instruction bodies with LLVM and both Lean replayers."""
import json
import subprocess
from pathlib import Path

from tests.raw_ports import WORDS
from tests.word_proofs import OPS, PAIRS
from tools import lean_replay

ROOT = Path(__file__).resolve().parents[1]
# Independent answers for inputs 7 and 13. The arithmetic range check is
# unconditional for these probes. The register theorems take arbitrary words.
SIGNED = ("inc", "dec", "neg", "twice", "add", "sub", "mul")
LOGIC = ("band", "bor", "bxor", "bnot")
ANSWERS = (8, 6, -7, 14, 20, -6, 91, 5, 15, 10, -8)


def assemble(work, cpu, rows):
    source = ".intel_syntax noprefix\n" if cpu == "x86_64" else ""
    source += "\n".join(mnemonic for mnemonic, _ in rows) + "\n"
    subprocess.run(["clang", "--target=" + cpu + "-linux-gnu", "-x", "assembler",
                    "-c", "-", "-o", "words.o"], cwd=work, input=source.encode(),
                   check=True, timeout=10)
    subprocess.run(["objcopy", "-I", "elf64-little", "-O", "binary", "--only-section=.text",
                    "words.o", "words.bin"], cwd=work, check=True, timeout=10)
    if (work / "words.bin").read_bytes() != b"".join(bytes.fromhex(raw) for _, raw in rows):
        raise AssertionError(f"{cpu} literal encodings differ from LLVM assembly")


def module(work, cpu, form, text, args, answer):
    source = work / "instruction.kn"
    rule = work / "answer.kn"
    image = work / "instruction.kpm"
    source.write_text(f'fn main()={form}.checked({args}) "{text}"\n')
    rule.write_text(f"spec()=out=={answer}\n")
    subprocess.run([ROOT / "slop-cross", "build", source, "--target", cpu, "--strict",
                    "--module", "--spec", rule, "-o", image], check=True, timeout=10)
    return image.read_bytes()


PROBES = """import InstructionEffects
open Kern Kern.WordReplay Slop.InstructionEffects
set_option maxRecDepth 16384
set_option maxHeartbeats 4000000

def probe (cpu : CPU) (k : Checked) (pair : Bool) : Bytes :=
  let load := code (n := 0) cpu
  let rhs := if pair then load .save ++ load (.literal 13) ++ load .swap else []
  envelope cpu 0 (if pair then 1 else 0)
    (framed cpu 0 (load (.literal 7) ++ rhs ++ bytes cpu k))

def observe (cpu : CPU) (image : Bytes) : Option (WordProof.Word × WordProof.Word) :=
  let s : Machine := ⟨fun r => if r == 0 then 7 else 13, 0, fun _ => 0, ⟨false, 0⟩⟩
  (run cpu image s s.flags).map fun t => (t.regs 0, t.regs 1)
"""


def controls(work, cpu, arch):
    # Start with ADD(7,13). Change its destination, double the first
    # operand, or select an x86 memory operand or an ARM shifted input.
    changes = (("4801c1", "4801c0", "480108") if cpu == "x86_64" else
               ("0100018b", "0000008b", "0004018b"))
    source = work / "changed.kn"
    for raw, expected in zip(changes, ("some (7,20)", "some (14,13)", "none"), strict=True):
        source.write_text(f'fn main()=bytes.checked(7,13) "{raw}"\n')
        result = subprocess.run([ROOT / "slop-cross", "--json", "check", source, "--target", cpu],
                                capture_output=True, timeout=10)
        if result.returncode != 1 or json.loads(result.stderr)["code"] != "E59":
            raise AssertionError((cpu, raw, "expected checked instruction rejection"))
        yield f"example : observe {arch} {list(bytes.fromhex(raw))} = {expected} := by decide +kernel"


def check(work):
    name = "InstructionEffects"
    (work / f"{name}.lean").write_bytes((lean_replay.PROOFS / f"{name}.lean").read_bytes())
    lines = lean_replay.check(work, name, compile_module=True)
    for theorem in ("transition", "footprint", "arithmetic", "bitwise", "field"):
        axioms = "propext, Classical.choice, Quot.sound" if theorem == "arithmetic" else "propext, Quot.sound"
        if f"'Slop.{name}.{theorem}' depends on axioms: [{axioms}]" not in lines:
            raise AssertionError(f"unexpected axioms for {theorem}")
    probes = [PROBES]
    for cpu, arch in (("x86_64", ".x86"), ("aarch64", ".arm")):
        rows = WORDS[cpu] + PAIRS[cpu] + OPS[cpu]
        assemble(work, cpu, rows)
        probes.extend(controls(work, cpu, arch))
        for op, answer, (asm, raw) in zip(SIGNED + LOGIC, ANSWERS, rows, strict=True):
            pair = op in ("add", "sub", "mul", "band", "bor", "bxor")
            args = "7,13" if pair else "7"
            first = module(work, cpu, "asm", asm, args, answer)
            second = module(work, cpu, "bytes", raw, args, answer)
            if first != second:
                raise AssertionError((cpu, op, "assembly and literal modules differ"))
            kind = "signed" if op in SIGNED else "logic"
            key = f"{arch} (.{kind} .{op})"
            probes.append(f"example : bytes {key} = {list(bytes.fromhex(raw))} := by decide +kernel")
            probes.append(f"example : probe {key} {str(pair).lower()} = {list(first)} := by decide +kernel")
    lean_replay.verify(work, "\n".join(probes), [])
