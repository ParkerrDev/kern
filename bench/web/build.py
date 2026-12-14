"""Build peers and check that the common driver retains the scalar code."""
import base64
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

OUT = Path("build/web-bench")
SRC = Path("bench/web")
CASES = ("clamp", "median", "between", "quotient", "remainder", "mask", "ripples")
REQUIRED = ("clang", "clang++", "rustc", "llvm-nm", "wasm-ld", "wasm2wat", "wat2wasm", "wasm-validate")


def run(*cmd):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True).stdout.strip()


def peers():
    versions = {tool: run(tool, "--version").splitlines()[0] for tool in REQUIRED}
    modules = {}
    for lang, tool, mode in (("C", "clang", "c"), ("C++", "clang++", "c++")):
        obj = OUT / f"{lang}.o"
        run(tool, "-x", mode, "--target=wasm32", "-ffreestanding", "-O3", "-c",
            SRC / "kernels.c", "-o", obj)
        modules[lang] = obj
    obj = OUT / "rust.o"
    run("rustc", "--crate-type=lib", "--emit=obj", "--target=wasm32-unknown-unknown",
        "-Copt-level=3", "-Ccodegen-units=1", "-Cpanic=abort", "-Clink-dead-code",
        "-Csymbol-mangling-version=v0", "bench/rust/src/lib.rs", "-o", obj)
    modules["Rust"] = obj
    names = run("llvm-nm", "--defined-only", "--extern-only", obj).splitlines()
    rust = {case: next(line.split()[-1] for line in names if re.search(
        rf" T _RNvC\w+_3lib{len(case)}{case}(B\w+)?$", line)) for case in CASES}
    if shutil.which("zig"):
        versions["zig"] = run("zig", "version")
        modules["Zig"] = OUT / "zig.o"
        run("zig", "build-obj", SRC / "kernels.zig", "-target", "wasm32-freestanding",
            "-O", "ReleaseFast", "-fllvm", f"-femit-bin={modules['Zig']}")
    asc = OUT / "asc.wasm"
    if shutil.which("asc"):
        versions["asc"] = run("asc", "--version")
        run("asc", SRC / "kernels.ts", "--optimize", "--runtime", "stub", "--noAssert", "-o", asc)
    return versions, modules, rust, asc


def isolate(raw, name, arity, out):
    # Disassemble a single leaf function. Preserve the parameter order,
    # locals and every instruction. Reject imports, globals and helpers.
    wat = run("wasm2wat", raw)
    index = re.search(r'\(export "' + re.escape(name) + r'" \(func (\d+)\)\)', wat)[1]
    start = wat.index(f"  (func (;{index};)")
    body = re.split(r"\n  \(|\n\)$", wat[start:], maxsplit=1)[0].rstrip()
    if body.endswith("))") and wat.endswith(body):
        body = body[:-1]
    body = re.sub(r"^  \(func \(;\d+;\) \(type \d+\)", '(func (export "main")', body)
    signature = "(param " + " ".join(["i64"] * arity) + ") (result i64)"
    if signature not in body or re.search(r"\b(call|global|memory|table|load|store)\b", body):
        raise ValueError(f"Expected a standalone word function of arity {arity} in {raw}")
    normalized = out.with_suffix(".leaf.wasm")
    text = out.with_suffix(".wat")
    text.write_text(f"(module {body})\n")
    run("wat2wasm", text, "-o", normalized)
    # The first 1280 KiB hold up to 32768 rows of five words. Results occupy the final 256 KiB.
    loads = " ".join(f"(i64.load offset={i*8} (local.get $p))" for i in range(arity))
    text.write_text(f"""(module {body}
  (memory (export "ram") 24)
  (func (export "run") (local $p i32) (local $q i32)
    (local.set $q (i32.const 1310720))
    (loop $rows
      (i64.store (local.get $q) (call 0 {loads}))
      (local.set $p (i32.add (local.get $p) (i32.const {8*arity})))
      (local.set $q (i32.add (local.get $q) (i32.const 8)))
      (br_if $rows (i32.lt_u (local.get $q) (i32.const 1572864))))))
""")
    run("wat2wasm", text, "-o", out)
    run("wasm-validate", out)
    leaf = normalized.read_bytes()
    return dict(bytes=len(leaf), sha256=hashlib.sha256(leaf).hexdigest(),
                driver=base64.b64encode(out.read_bytes()).decode(),
                original=base64.b64encode(raw.read_bytes()).decode(), export=name)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    versions, modules, rust, asc = peers()
    tasks = {}
    for case in CASES:
        arity = {"median": 3, "between": 3, "mask": 3, "ripples": 5}.get(case, 1)
        raw = OUT / f"{case}-Kern.wasm"
        folder = {"ripples": "docs/web", "mask": "examples",
                  "remainder": SRC, "quotient": SRC}.get(case, "bench")
        source = Path(folder) / f"{case}.kn"
        run("./kern", "build", source, "--target", "wasm32", "-o", raw)
        variants = {"Kern": (raw, "main")}
        for lang, obj in modules.items():
            raw = OUT / f"{case}-{lang}.wasm"
            name = rust[case] if lang == "Rust" else case
            run("wasm-ld", "--no-entry", "--strip-all", f"--export={name}", obj, "-o", raw)
            variants[lang] = (raw, name)
        if "asc" in versions:
            variants["AssemblyScript"] = (asc, case)
        tasks[case] = {lang: isolate(raw, name, arity, OUT / f"{case}-{lang}.driver.wasm")
                       for lang, (raw, name) in variants.items()}
    data = dict(versions=versions, tasks=tasks,
                missing=[name for tool, name in (("asc", "AssemblyScript"), ("zig", "Zig"))
                         if tool not in versions])
    (OUT / "modules.json").write_text(json.dumps(data))
    return data


if __name__ == "__main__":
    build()
