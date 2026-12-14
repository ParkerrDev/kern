"""Cross-link Lights as a standalone Windows GUI application."""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path

from native.desktop.build import module_object
from native.desktop.windows.link import MACHINES
from rune.hello.build import SPEC, compose

HERE = Path(__file__).resolve().parent


def libraries(work, machine, extra=""):
    declarations = (HERE / "win32.h").read_text() + "\n" + extra
    imports = {}
    for dll, name in re.findall(r"^IMPORT\((\w+), [^,]+, (\w+)\)", declarations, re.MULTILINE):
        imports.setdefault(dll, []).append(name)
    if machine == "arm64":
        imports["kernel32"].append("IsProcessorFeaturePresent")
    for dll, names in imports.items():
        definition = work / (dll + ".def")
        library = work / (dll + ".lib")
        definition.write_text(f"LIBRARY {dll}.dll\nEXPORTS\n" + "\n".join(names) + "\n")
        subprocess.run(["llvm-dlltool", "-m", machine, "-d", definition, "-l", library],
                       check=True)
        yield library


def link_host(cpu, work, source, bridge, exe, *, module="module.kpm"):
    dll_machine, machine = MACHINES[cpu]
    host = work / "windows.obj"
    subprocess.run(["clang", "-target", f"{cpu}-pc-windows-msvc", "-std=c11", "-O2",
                    "-ffreestanding", "-nostdinc", "-Wall", "-Wextra", "-Werror",
                    "-I", work, "-c", source, "-o", host], check=True)
    subprocess.run(["lld-link", f"/machine:{machine}", "/subsystem:windows", "/entry:start",
                    "/nodefaultlib", "/timestamp:0", "/threads:1", "/stack:2097152,1114112",
                    f"/out:{exe}", host, bridge, *libraries(work, dll_machine, source.read_text())], check=True)
    if exe.read_bytes().count((work / module).read_bytes()) != 1:
        raise ValueError("link changed the embedded module")


def build(cpu, output):
    if output.suffix.lower() != ".exe":
        raise ValueError("expected an .exe destination")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        bridge, arity = module_object(work, compose(work), SPEC, cpu, "windows", fast_crc=True)
        if arity != 7:
            raise ValueError("expected seven arguments to the scene")
        exe = work / "lights.exe"
        link_host(cpu, work, HERE / "host.c", bridge, exe)
        exe.replace(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--target", required=True, choices=sorted(MACHINES))
    cli.add_argument("-o", dest="output", type=Path, required=True)
    args = cli.parse_args()
    try:
        build(args.target, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        cli.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
