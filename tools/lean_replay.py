"""Replay a generated certificate against fresh local copies of its Lean dependencies."""
import os
import subprocess
import tempfile
from pathlib import Path

PROOFS = Path(__file__).resolve().parents[1] / "proofs"


def check(work, name, *, compile_module=False):
    cmd = ["lean", "-j1", "-t0", "-M2048", "-DwarningAsError=true", f"{name}.lean"]
    if compile_module:
        cmd.extend(["-o", f"{name}.olean"])
    result = subprocess.run(cmd, cwd=work, env=dict(os.environ, LEAN_PATH=str(work)),
                            capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise ValueError(f"Lean rejected {name}: " + (result.stderr + result.stdout)[:500])
    return result.stdout.splitlines()


def prepare(work, modules):
    for name in modules:
        (work / f"{name}.lean").write_bytes((PROOFS / f"{name}.lean").read_bytes())
        check(work, name, compile_module=True)


def verify(work, text, theorems):
    (work / "Certificate.lean").write_text(text, encoding="utf-8")
    lines = check(work, "Certificate")
    for theorem in theorems:
        line = f"'{theorem}' depends on axioms: [propext, Classical.choice, Quot.sound]"
        if line not in lines:
            raise ValueError("missing kernel proof or unexpected axioms")


def replay(text, modules, theorems):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        prepare(work, modules)
        verify(work, text, theorems)
