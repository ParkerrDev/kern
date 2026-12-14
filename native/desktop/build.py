"""Build a verified pure Kern program for a desktop target from Linux."""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path

from .macos import link as macos
from .windows import link as windows

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CPUS = {"x86_64": 62, "aarch64": 183}
SYSTEMS = {"windows": windows, "macos": macos}
TARGETS = {f"{cpu}-{system}": (cpu, system) for cpu in CPUS for system in (*SYSTEMS, "linux")}


def module_object(work, source, spec, cpu, system, flags=(), *, fast_crc=False):
    module = work / "module.kpm"
    subprocess.run([ROOT / "kern-cross", "build", source, "--target", cpu, "--spec", spec,
                    "--module", *flags, "-o", module], check=True)
    subprocess.run([ROOT / "kern-cross", "audit", module], check=True, capture_output=True)
    data = module.read_bytes()
    magic, machine, arity, entry, size, stack = struct.unpack_from("<4sIIIQQ", data)
    if (magic != b"KPM1" or machine != CPUS[cpu] or arity > 32 or
            size != len(data) or not 32 <= entry < size - 8 or stack > 1 << 20):
        raise ValueError("unexpected Kern module header")
    return assemble_bridge(work, cpu, system, arity, size, entry, fast_crc), arity


def assemble_bridge(work, cpu, system, arity, size, entry, fast_crc):
    """Linkers opting into ARM64 detection supply getauxval or IsProcessorFeaturePresent."""
    triple = {"windows": f"{cpu}-pc-windows-msvc", "linux": f"{cpu}-linux-gnu",
              "macos": ("arm64" if cpu == "aarch64" else cpu) + "-apple-macos11"}[system]
    obj = work / "bridge.o"
    subprocess.run(["clang", "-target", triple, f"-DKERN_ARITY={arity}",
                    f"-DKERN_BYTES={size}", f"-DKERN_ENTRY={entry}",
                    *(["-DKERN_FAST_CRC"] if fast_crc else []), "-I", ROOT,
                    "-c", HERE / "bridge.S", "-o", obj], check=True, cwd=work)
    return obj


def verify_image(image, expected, linked):
    # Hosts depend on the platform linker. Check the entire Kern payload.
    matches = image.count(expected) == 1 if linked else image == expected
    if not expected or not matches:
        raise ValueError("Kern build differs from replay")


def build(source, spec, output, target, flags=()):
    cpu, system = TARGETS[target]
    source, spec = source.resolve(strict=True), spec.resolve(strict=True)
    output = output.absolute()
    if output.exists() and any(output.samefile(p) for p in (source, spec, ROOT / "kern-cross")):
        raise ValueError("output would overwrite an input")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        exe = work / ("program.exe" if system == "windows" else "program")
        if system == "linux":
            subprocess.run([ROOT / "kern-cross", "build", source, "--spec", spec, "--target", cpu,
                            *flags, "-o", exe], check=True)
        else:
            obj, arity = module_object(work, source, spec, cpu, system, flags)
            SYSTEMS[system].build(work, cpu, obj, exe, arity)
            module = (work / "module.kpm").read_bytes()
            verify_image(exe.read_bytes(), module, linked=True)
        exe.chmod(0o755)
        exe.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--target", required=True, choices=sorted(TARGETS))
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("-o", dest="output", type=Path, required=True)
    parser.add_argument("--order", action="store_true")
    parser.add_argument("--no-solver", action="store_true")
    args = parser.parse_args()
    flags = (["--order"] if args.order else []) + (["--no-solver"] if args.no_solver else [])
    try:
        build(args.source, args.spec, args.output, args.target, flags)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
