"""Link on the target platform and run the window's scene tests without a display."""
from hashlib import sha256
import json
from pathlib import Path
import platform
import shlex
import subprocess
import tempfile


def linux(root, destination):
    flags = subprocess.check_output(["pkg-config", "--cflags", "--libs", "gtk4"], text=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        exe = Path(tmp) / "todo"
        subprocess.run(["clang", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        root / "host.c", root / "bridge.o", *shlex.split(flags), "-lm",
                        "-o", exe], check=True)
        verify(root, exe)
        exe.replace(destination)


def verify(root, binary):
    module = (root / "module.ksm").read_bytes()
    if module[:4] != b"KSM1" or binary.read_bytes().count(module) != 1:
        raise ValueError("embedded task changed")


def replay(root):
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos"}.get(platform.system().lower(), platform.system().lower())
    kit = json.loads((root / "kit.json").read_bytes())
    if kit["target"] != f"{cpu}-{system}":
        raise ValueError("kit does not match the host")
    for name, digest in kit["inputs"].items():
        if sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"input changed: {name}")
    binary = root / {"linux": "todo", "macos": "Todo.app/Contents/MacOS/Todo",
                     "windows": "Todo.exe"}[system]
    if not binary.exists():
        if system == "linux":
            linux(root, binary)
        elif system == "macos":
            import bundle
            import platform_link
            bundle.appkit(root, cpu, platform_link)
    verify(root, binary)
    subprocess.run([binary, "/test" if system == "windows" else "--test"], check=True, timeout=45)
    return dict(target=kit["target"], module_sha256=kit["inputs"]["module.ksm"],
                bytes=binary.stat().st_size, scene="passed")


if __name__ == "__main__":
    print(json.dumps(replay(Path(__file__).resolve().parent)))
