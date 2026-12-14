"""Link the staged, verified Lights object to an AppKit application."""
import os
import plistlib
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

MACHINES = {62: ("x86_64", 0x01000007), 183: ("arm64", 0x0100000C)}


def compile_app(work, machine, app, binary):
    base = ["clang", "-target", f"{machine}-apple-macos11", "-std=c11", "-fobjc-arc",
            "-O2", "-Wall", "-Wextra", "-Werror"]
    source, bridge = work / "macos/host.m", work / "bridge.o"
    if sys.platform == "darwin":
        subprocess.run([*base, source, bridge, "-framework", "AppKit", "-framework",
                        "Foundation", "-o", binary], check=True)
        subprocess.run(["codesign", "--force", "--sign", "-", app], check=True)
        subprocess.run(["codesign", "--verify", "--strict", app], check=True)
        return
    if not os.environ.get("SDKROOT"):
        raise ValueError("set SDKROOT to a local MacOSX.sdk or link the staged object on macOS")
    sdk = Path(os.environ["SDKROOT"]).resolve(strict=True)
    version = plistlib.loads((sdk / "SDKSettings.plist").read_bytes())["Version"]
    obj = app.parent / "host.o"
    subprocess.run([*base, "-isysroot", sdk, "-c", source, "-o", obj], check=True)
    subprocess.run(["ld64.lld", "--threads=1", "-arch", machine, "-arch_errors_fatal",
                    "-platform_version", "macos", "11.0", version, "-adhoc_codesign",
                    "-syslibroot", sdk, obj, bridge, "-framework", "AppKit", "-framework",
                    "Foundation", "-lobjc", "-lSystem", "-o", binary], check=True)


def link(work, destination):
    payload = (work / "module.kpm").read_bytes()
    if len(payload) < 40:
        raise ValueError("truncated Lights module")
    magic, cpu, arity, _, size, _ = struct.unpack_from("<4sIIIQQ", payload)
    if magic != b"KPM1" or arity != 7 or size != len(payload) or cpu not in MACHINES:
        raise ValueError("expected a seven-argument Lights module")
    machine, cputype = MACHINES[cpu]
    if destination.suffix != ".app":
        raise ValueError("output must end in .app")
    if destination.exists():
        raise FileExistsError(f"bundle already exists, choose another output: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        app = Path(tmp) / destination.name
        binary = app / "Contents/MacOS/Lights"
        binary.parent.mkdir(parents=True)
        info = {
            "CFBundleIdentifier": "org.kern.RuneHello",
            "CFBundleName": "Lights",
            "CFBundleExecutable": binary.name,
            "CFBundlePackageType": "APPL",
            "CFBundleVersion": "1",
            "CFBundleShortVersionString": "1.0",
            "LSMinimumSystemVersion": "11.0",
            "NSHighResolutionCapable": True,
        }
        (app / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
        compile_app(work, machine, app, binary)
        image = binary.read_bytes()
        if struct.unpack_from("<II4xI", image) != (0xFEEDFACF, cputype, 2):
            raise ValueError("unexpected Mach-O architecture or file type")
        if image.count(payload) != 1:
            raise ValueError("link changed the checked Lights module")
        app.rename(destination)
    print(destination)


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    try:
        link(root, root / "Lights.app")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
