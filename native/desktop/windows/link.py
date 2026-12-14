"""Link a verified Kern module as a freestanding Windows console program."""

from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
MACHINES = {"x86_64": ("i386:x86-64", "x64"), "aarch64": ("arm64", "arm64")}


def build(work: Path, arch: str, module: Path, output: Path, arity: int) -> None:
    dll_machine, machine = MACHINES[arch]
    host = work / "windows-host.obj"
    imports = work / "kernel32.lib"
    subprocess.run(
        [
            "clang", "-target", f"{arch}-pc-windows-msvc", "-std=c11", "-Oz",
            "-ffreestanding", "-nostdinc", "-Wall", "-Wextra", "-Werror",
            f"-DKERN_ARITY={arity}", "-c", HERE / "host.c", "-o", host,
        ],
        check=True,
    )
    subprocess.run(
        [
            "llvm-dlltool", "-m", dll_machine, "-d", HERE / "kernel32.def", "-l", imports,
        ],
        check=True,
    )
    # Kern frames can span multiple pages without stack probes. Commit the
    # full 1 MiB budget plus 64 KiB for startup before entering the module.
    subprocess.run(
        [
            "lld-link", f"/machine:{machine}", "/subsystem:console", "/entry:start",
            "/nodefaultlib", "/timestamp:0", "/threads:1", "/stack:2097152,1114112",
            f"/out:{output}", host, module, imports,
        ],
        check=True,
    )
