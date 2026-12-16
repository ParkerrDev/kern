"""Compile a Kern stream task and link a native binary stdin/stdout host."""

import argparse
import struct
import subprocess
import tempfile
from pathlib import Path

from . import link

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMPILER = ROOT / "kern-cross"
CPUS = {"x86_64": 62, "aarch64": 183}
TARGETS = {
    f"{cpu}-{system}": (cpu, system)
    for cpu in CPUS
    for system in ("linux", "macos", "windows")
}
HEADER = struct.Struct("<4sIIIQQ")
INPUT_LIMIT = 16 << 20
OUTPUT_LIMIT = 64 << 20


def assemble(work, cpu, system, storage, entry, size, *, fast_crc=False, symbol="kern_stream"):
    arch = "arm64" if cpu == "aarch64" else cpu
    triple = {
        "windows": f"{cpu}-pc-windows-msvc",
        "macos": f"{arch}-apple-macos11",
        "linux": f"{cpu}-linux-gnu",
    }[system]
    obj = work / "bridge.o"
    subprocess.run(
        [
            "clang",
            "-target",
            triple,
            f"-DKERN_STORAGE={storage}",
            f"-DKERN_BYTES={size}",
            f"-DKERN_ENTRY={entry}",
            *(["-DKERN_FAST_CRC"] if fast_crc else []),
            *([f"-Dkern_stream={symbol}", f"-D_kern_stream=_{symbol}"]
              if symbol != "kern_stream" else []),
            "-I",
            ROOT,
            "-c",
            HERE / "bridge.S",
            "-o",
            obj,
        ],
        cwd=work,
        check=True,
    )
    return obj


def module(work, source, cpu, *, chunks=False):
    path = work / "module.ksm"
    subprocess.run(
        [COMPILER, "build", source, "--target", cpu, "--io", "--stream",
         *(["--chunks"] if chunks else []), "-o", path],
        check=True,
    )
    subprocess.run([COMPILER, "audit", path], capture_output=True, check=True)
    data = path.read_bytes()
    magic, machine, storage, entry, size, stack = HEADER.unpack_from(data)
    if (
        magic != (b"KSC1" if chunks else b"KSM1")
        or machine != CPUS[cpu]
        or size != len(data)
        or not HEADER.size <= entry < size - (12 if chunks else 8)
        or stack > 1 << 20
        or not 80 <= storage <= 512 << 20
        or (cpu == "aarch64" and (entry | size) % 4)
    ):
        raise ValueError("invalid Kern stream module")
    return data, storage, entry


def build(
    source,
    output,
    target,
    *,
    input_limit=INPUT_LIMIT,
    output_limit=OUTPUT_LIMIT,
    session=False,
    chunks=False,
):
    cpu, system = TARGETS[target]
    source = source.resolve(strict=True)
    output = output.absolute()
    if output.exists() and any(output.samefile(p) for p in (source, COMPILER)):
        raise ValueError("output would overwrite an input")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        data, storage, entry = module(work, source, cpu, chunks=chunks)
        if chunks:
            if type(input_limit) is not int or not 1 <= input_limit <= 512 << 20:
                raise ValueError("invalid chunk capacity")
            direct, = struct.unpack_from("<I", data, -12)
            if direct > storage - 80:
                raise ValueError("invalid direct input capacity")
            if direct:
                input_limit = min(input_limit, direct)
        obj = assemble(work, cpu, system, storage, entry, len(data))
        exe = work / ("program.exe" if system == "windows" else "program")
        link.build(
            work,
            cpu,
            system,
            obj,
            exe,
            storage,
            input_limit,
            output_limit,
            session=session,
            chunks=chunks,
        )
        if exe.read_bytes().count(data) != 1:
            raise ValueError("link changed the embedded stream module")
        exe.chmod(0o755)
        exe.replace(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path)
    cli.add_argument("--target", choices=sorted(TARGETS), required=True)
    cli.add_argument("-o", type=Path, dest="output", required=True)
    cli.add_argument(
        "--input-limit", type=int, default=INPUT_LIMIT, help="bytes of standard input, per step with --chunks"
    )
    cli.add_argument(
        "--output-limit",
        type=int,
        default=OUTPUT_LIMIT,
        help="bytes of standard output",
    )
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument(
        "--chunks",
        action="store_true",
        help="run chunk per input block and main at EOF, with one output transaction",
    )
    mode.add_argument(
        "--session",
        action="store_true",
        help="share task state across length-prefixed transactions",
    )
    args = cli.parse_args()
    try:
        build(
            args.source,
            args.output,
            args.target,
            input_limit=args.input_limit,
            output_limit=args.output_limit,
            session=args.session,
            chunks=args.chunks,
        )
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        cli.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
