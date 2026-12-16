"""Build a verified pure Metal Lang program for a desktop target from Linux."""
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


def compile_module(work, source, spec, cpu, flags):
    module = work / "module.kpm"
    subprocess.run([ROOT / "kern-cross", "build", source, "--target", cpu, "--spec", spec,
                    "--module", *flags, "-o", module], check=True)
    subprocess.run([ROOT / "kern-cross", "audit", module], check=True, capture_output=True)
    data = module.read_bytes()
    if len(data) < 40:
        raise ValueError("incomplete Kern module")
    magic, machine, arity, entry, size, stack = struct.unpack_from("<4sIIIQQ", data)
    if (magic != b"KPM1" or machine != CPUS[cpu] or arity > 32 or
            size != len(data) or not 32 <= entry < size - 8 or stack > 1 << 20):
        raise ValueError("unexpected Kern module header")
    return data, arity, entry


def module_object(work, source, spec, cpu, system, flags=(), *, fast_crc=False):
    data, arity, entry = compile_module(work, source, spec, cpu, flags)
    return assemble_bridge(work, cpu, system, arity, len(data), entry, fast_crc), arity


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


def verify_linux_frame(image, module, cpu):
    """For functions without failure exits the two bodies must be identical."""
    from tools.module_replay import linux_frame
    if linux_frame(image, module, cpu) != module[32:-8]:
        raise ValueError("Linux frame differs from the checked module")


def build(source, spec, output, target, flags=(), *,
          word_proof=False, program_proof=False, laws=None):
    if laws is not None and not program_proof:
        raise ValueError("--laws requires --program-proof")
    if word_proof and program_proof:
        raise ValueError("choose one replay model")
    proof = word_proof or program_proof
    if program_proof and "--no-solver" in flags:
        raise ValueError("program replay requires Z3")
    cpu, system = TARGETS[target]
    source, spec = source.resolve(strict=True), spec.resolve(strict=True)
    output = output.absolute()
    inputs = (source, spec, ROOT / "kern-cross", laws)
    if output.exists() and any(output.samefile(p) for p in inputs if p is not None):
        raise ValueError("output would overwrite an input")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        exe = work / ("program.exe" if system == "windows" else "program")
        if proof:
            if program_proof:
                from tools.program_replay import MAX_ELF as limit, MAX_SPEC as max_spec, read, verify
            else:
                from tools.word_replay import MAX_BYTES as max_spec, MAX_LINUX_BYTES as limit, read, verify
            rule = read(spec, max_spec)
            options = {"laws": read(laws, max_spec)} if laws is not None else {}
        if system != "linux" or proof:
            module, arity, entry = compile_module(work, source, spec, cpu, flags)
        if system == "linux":
            subprocess.run([ROOT / "kern-cross", "build", source, "--spec", spec, "--target", cpu,
                            *flags, "-o", exe], check=True)
            if proof:
                verify(rule, [module], cpu, linux_images=[read(exe, limit)], **options)
        else:
            from tools.desktop_bridge import check
            if program_proof:
                verify(rule, [module], cpu, **options)
            obj = assemble_bridge(work, cpu, system, arity, len(module), entry, False)
            SYSTEMS[system].build(work, cpu, obj, exe, arity)
            image = exe.read_bytes()
            if word_proof:
                verify(rule, [module], cpu, linked_images=[image], system=system)
            else:
                check(image, module, cpu, system)
        exe.chmod(0o755)
        exe.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--target", required=True, choices=sorted(TARGETS))
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("-o", dest="output", type=Path, required=True)
    parser.add_argument("--laws", type=Path, help="additional entry laws for --program-proof")
    parser.add_argument("--order", action="store_true")
    parser.add_argument("--no-solver", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--program-proof", action="store_true",
                       help="check an acyclic integer program independently with Z3")
    group.add_argument("--word-proof", action="store_true",
                        help="require independent Lean replay of the emitted word function")
    args = parser.parse_args()
    flags = (["--order"] if args.order else []) + (["--no-solver"] if args.no_solver else [])
    try:
        build(args.source, args.spec, args.output, args.target, flags, word_proof=args.word_proof,
              program_proof=args.program_proof, laws=args.laws)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
