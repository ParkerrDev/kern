"""Link a Kern object against the macOS command-line host without an SDK."""
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
MACHINES = {"x86_64": "x86_64", "aarch64": "arm64"}


def build(work, arch, module, output, arity):
    cpu = MACHINES[arch]
    host = work / "macos.o"
    subprocess.run([
        "clang", "-target", f"{cpu}-apple-macos11", "-std=c11", "-ffreestanding",
        "-nostdinc", "-Os", "-Wall", "-Wextra", "-Werror", f"-DKERN_ARITY={arity}",
        "-c", HERE / "host.c", "-o", host,
    ], check=True)
    subprocess.run([
        "ld64.lld", "--threads=1", "-arch", cpu, "-arch_errors_fatal",
        "-platform_version", "macos", "11.0", "11.0", "-adhoc_codesign",
        host, module, HERE / "libSystem.tbd", "-o", output,
    ], check=True)
