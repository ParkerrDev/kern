"""Replay the lossless WebP kit using the Python standard library."""

import argparse
import json
import platform
import sys
from base64 import b64decode
from pathlib import Path

if __package__:
    from rune.animated.replay import REVISION, check, digest
else:
    from replay import REVISION, check, digest

STATS = {"timelines": 0, "samples": 0, "draws": 31, "pixels": 138689, "rejected": 28}


def replay(root, qemu=False):
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos", "win32": "windows", "linux": "linux"}[sys.platform]
    if qemu:
        if (cpu, system) != ("x86_64", "linux"):
            raise ValueError("QEMU replay expects x86-64 Linux")
        cpu = "aarch64"
    target = f"{cpu}-{system}"
    folder = root / target if (root / target).is_dir() else root
    exe = folder / ("webp.exe" if system == "windows" else "webp")
    command = ["qemu-aarch64-static", exe] if qemu else [exe]
    files = [
        exe,
        root / "protocol.py",
        root / "replay.py",
        root / "replay_webp.py",
        root / "webp.json",
    ]
    hashes = {path.name: digest(path.read_bytes()) for path in files}
    rows = json.loads((root / "webp.json").read_bytes())
    cases = (
        (task, name, b64decode(data, validate=True), expected)
        for task, name, data, expected in rows
    )
    stats = check({"webp": command}, cases)
    if stats != STATS:
        raise ValueError(f"incomplete replay {stats}")
    return {
        "target": target,
        "execution": "qemu" if qemu else "native",
        "machine": platform.machine(),
        "system": platform.release(),
        "revision": REVISION,
        "files": hashes,
        "stats": stats,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qemu", action="store_true")
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()
    result = json.dumps(
        replay(Path(__file__).resolve().parent, args.qemu), sort_keys=True
    )
    if args.receipt:
        args.receipt.write_bytes((result + "\n").encode())
    print(result)
