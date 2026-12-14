"""Link a Todo kit where needed and replay the scene without a display."""
import json
import platform
import plistlib
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path

IMAGES = {"linux": "todo", "macos": "Todo.app/Contents/MacOS/Todo", "windows": "Todo.exe"}


def appkit(root, cpu, linker):
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        app = Path(tmp) / "Todo.app"
        binary = app / "Contents/MacOS/Todo"
        binary.parent.mkdir(parents=True)
        info = {
            "CFBundleIdentifier": "org.kern.RuneTodo",
            "CFBundleName": "Todo", "CFBundleExecutable": binary.name,
            "CFBundlePackageType": "APPL", "CFBundleVersion": "1",
            "CFBundleShortVersionString": "1.0", "LSMinimumSystemVersion": "11.0",
            "NSHighResolutionCapable": True,
        }
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
        linker.compile_app(root, "arm64" if cpu == "aarch64" else cpu, app, binary)
        app.rename(root / "Todo.app")


def replay(root):
    from verify import embedded

    kit = json.loads((root / "kit.json").read_bytes())
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos", "linux": "linux", "win32": "windows"}[sys.platform]
    if kit["target"] != f"{cpu}-{system}":
        raise ValueError("kit does not match the current machine")
    for name, digest in kit.pop("inputs").items():
        if sha256((root / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"changed input {name}")
    binary = root / IMAGES[system]
    if system != "windows" and not binary.exists():
        import platform_link
        if system == "linux":
            platform_link.link(root, binary)
        else:
            appkit(root, cpu, platform_link)
    data = binary.read_bytes()
    embedded(data, kit["module_sha256"])
    flag = "/test" if system == "windows" else "--test"
    subprocess.run([binary, flag], check=True, timeout=30)
    return dict(**kit, bytes=len(data), image_sha256=sha256(data).hexdigest(),
                system=platform.release(), scene="passed")


if __name__ == "__main__":
    print(json.dumps(replay(Path(__file__).resolve().parent)))
