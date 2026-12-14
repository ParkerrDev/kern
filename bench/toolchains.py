"""Common compiler and interpreter invocations for the benchmark fixtures."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

rustc = subprocess.check_output(["rustup", "which", "rustc"], text=True).strip()
anyhow = Path("bench/rust/target/release/deps")
rlib = max(anyhow.glob("libanyhow-*.rlib"), key=lambda p: p.stat().st_mtime)
cases = {
    "Kern": (["./kern", "build"], "bench/clamp.kn", []),
    "Kern+laws": (["./kern", "build"], "examples/clamp.kn",
                  ["--laws", "examples/laws.kn"]),
    "C": (["gcc", "-O2", "-s"], "bench/clamp.c", []),
    "C++": (["g++", "-std=c++20", "-O2", "-s"], "bench/clamp.cpp", []),
    "Rust": ([rustc, "--edition=2024", "-O", "-Cstrip=symbols",
              "--extern", f"anyhow={rlib}"], "bench/rust/src/main.rs", []),
}

scripts = {}
if "--compare" in sys.argv:
    os.environ["BEND_NO_TELEMETRY"] = "1"
    go = os.environ.get("GO") or shutil.which("go")
    zero = shutil.which("zero")
    zig = str(next(Path(sys.prefix).glob("lib/python*/site-packages/ziglang/zig")))
    options = {
        "Branches": (["./kern", "build"], "bench/branches.kn", []),
        "Strict": (["./kern", "build"], "examples/clamp.kn",
                   ["--strict", "--laws", "examples/laws.kn"]),
        "Bend": (["bend"], "bench/clamp.bend", []),
        "Go": ([go, "build"], "bench/clamp.go", []),
        "Lean": (["lean"], "bench/Clamp.lean", []),
        "Swift": (["swiftc", "-O"], "bench/clamp.swift", []),
        "Zig": ([zig, "build-exe"], "bench/clamp.zig", []),
        "Zero": ([zero], "bench/clamp.0", []),
    }
    if go and subprocess.run([go, "version"], capture_output=True).returncode:
        options.pop("Go")
        print("Unavailable: Go (set GO to the compiler path)")
    for name, row in options.items():
        if row[0][0] and shutil.which(row[0][0]):
            cases[name] = row
        else:
            print(f"Unavailable: {name}")
    for name, tool, src in [("Python","python3","bench/clamp.py"),
                            ("Ruby","ruby","bench/clamp.rb"),
                            ("Lua","lua","bench/clamp.lua")]:
        if shutil.which(tool):
            scripts[name] = [shutil.which(tool), src]
        else:
            print(f"Unavailable: {name}")


def sources(name, task, *, separate_laws=False):
    if name in scripts:
        return scripts[name][1].replace("clamp", task), []
    _, src, extra = cases[name]
    if name in {"Kern", "Strict"} and separate_laws:
        src = "bench/clamp.kn" if task == "clamp" else f"bench/compact/{task}.kn"
        return src, ["--strict", "--laws", f"bench/{task}.laws.kn"] if name == "Strict" else []
    if name == "Rust" and task != "clamp":
        return f"bench/rust/src/bin/{task}.rs", []
    return src.replace("clamp", task).replace("Clamp", task.title()), extra


def commands(name, dest, folder, task=None):
    src, extra = sources(name, task or "clamp", separate_laws=task is not None)
    opts = cases[name][0]
    tool = shutil.which(opts[0])
    if name == "Go":
        return [[tool, "build", "-ldflags=-s -w", "-o", dest, src]]
    if name == "Lean":
        c_file = f"{folder}/lean.c"
        return [[tool, "-c", c_file, src], [shutil.which("leanc"), "-O2", "-o", dest, c_file]]
    if name == "Zero":
        graph = f"{folder}/program.graph"
        return [[tool, "import", "--out", graph, src],
                [tool, "build", "--release", "tiny", "--out", dest, graph]]
    if name == "Zig":
        return [[tool, "build-exe", src, "-lc", "-OReleaseSmall", "--cache-dir",
                 f"{folder}/zig-cache", f"-femit-bin={dest}"]]
    return [[tool, *opts[1:], src, *extra, "-o", dest]]
