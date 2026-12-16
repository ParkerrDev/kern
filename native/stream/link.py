"""Cross-link one checked Kern stream task with a binary stdin/stdout host."""

import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS = {"x86_64": ("i386:x86-64", "x64"), "aarch64": ("arm64", "arm64")}


def build(
    work, cpu, system, obj, exe, storage, input_limit, output_limit, *, session=False, chunks=False
):
    if cpu not in WINDOWS or system not in ("linux", "macos", "windows"):
        raise ValueError("unsupported stream target")
    for n, minimum in ((storage, 80), (input_limit, 0), (output_limit, 0)):
        if type(n) is not int or not minimum <= n <= 512 << 20:
            raise ValueError("invalid stream capacity")

    if chunks and (session or not input_limit):
        raise ValueError("chunks need a positive input limit without session framing")

    arch = "arm64" if cpu == "aarch64" else cpu
    triple = {
        "linux": f"{cpu}-linux-gnu",
        "macos": f"{arch}-apple-macos11",
        "windows": f"{cpu}-pc-windows-msvc",
    }[system]
    host = work / "stream-host.o"
    subprocess.run(
        [
            "clang",
            "-target",
            triple,
            "-std=c11",
            "-ffreestanding",
            "-nostdinc",
            "-Os",
            "-Wall",
            "-Wextra",
            "-Werror",
            *(["-DKERN_SESSION"] if session else []),
            *(["-DKERN_CHUNKS"] if chunks else []),
            f"-DKERN_STORAGE={storage}",
            f"-DKERN_INPUT={input_limit}",
            f"-DKERN_OUTPUT={output_limit}",
            "-c",
            HERE / "host.c",
            "-o",
            host,
        ],
        check=True,
    )
    if system == "windows":
        dll_machine, machine = WINDOWS[cpu]
        imports = work / "kernel32.lib"
        subprocess.run(
            [
                "llvm-dlltool",
                "-m",
                dll_machine,
                "-d",
                HERE / "kernel32.def",
                "-l",
                imports,
            ],
            check=True,
        )
        # The task uses a private stack without Windows guard-page probes.
        subprocess.run(
            [
                "lld-link",
                f"/machine:{machine}",
                "/subsystem:console",
                "/entry:start",
                "/nodefaultlib",
                "/timestamp:0",
                "/threads:1",
                "/stack:2097152,2097152",
                f"/out:{exe}",
                host,
                obj,
                imports,
            ],
            check=True,
        )
    elif system == "macos":
        subprocess.run(
            [
                "ld64.lld",
                "--threads=1",
                "-arch",
                arch,
                "-arch_errors_fatal",
                "-platform_version",
                "macos",
                "11.0",
                "11.0",
                "-adhoc_codesign",
                host,
                obj,
                HERE / "libSystem.tbd",
                "-o",
                exe,
            ],
            check=True,
        )
    else:
        subprocess.run(
            [
                "ld.lld",
                "--threads=1",
                "-static",
                "-pie",
                "--no-dynamic-linker",
                "-z",
                "noexecstack",
                "-e",
                "_start",
                host,
                obj,
                "-o",
                exe,
            ],
            check=True,
        )
