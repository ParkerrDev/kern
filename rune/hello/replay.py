"""Run the linked Lights application's display-free checks on its own platform."""
import json
import platform
import struct
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

IMAGES = {"linux": "lights", "macos": "Lights.app/Contents/MacOS/Lights", "windows": "Lights.exe"}


def embedded(image, expected):
    start = image.find(b"KPM1")
    while start >= 0:
        if start + 32 <= len(image):
            length = struct.unpack_from("<Q", image, start + 16)[0]
            if 40 <= length <= len(image) - start:
                module = image[start:start + length]
                if sha256(module).hexdigest() == expected and image.count(module) == 1:
                    return
        start = image.find(b"KPM1", start + 1)
    raise ValueError("application does not contain exactly one copy of the checked module")


def replay(root):
    kit = json.loads((root / "kit.json").read_bytes())
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos", "linux": "linux", "win32": "windows"}[sys.platform]
    if kit["target"] != f"{cpu}-{system}":
        raise ValueError("kit does not match the current machine")
    binary = root / IMAGES[system]
    if system != "windows" and not binary.exists():
        subprocess.run([sys.executable, "-B", root / "link.py"], check=True, timeout=90)
    image = binary.read_bytes()
    embedded(image, kit["module_sha256"])
    flag = "/test" if system == "windows" else "--test"
    subprocess.run([binary, flag], check=True, timeout=20)
    return dict(**kit, bytes=len(image), image_sha256=sha256(image).hexdigest(),
                system=platform.release(), scene="passed")


if __name__ == "__main__":
    print(json.dumps(replay(Path(__file__).resolve().parent)))
