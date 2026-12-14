"""Replay a portable image timing and GIF corpus using only the Python standard library."""

import argparse
import json
import platform
import subprocess
import sys
from base64 import b64decode
from hashlib import sha256
from pathlib import Path

if __package__:
    from . import protocol
else:
    import protocol

HERE = Path(__file__).resolve().parent
REVISION = "6310d14246e7dc3955f74990ef5604388c18e086"


def digest(data):
    return sha256(data).hexdigest()


def verify(task, name, packet, expected, output, status):
    if expected is None:
        if status != 64 or output:
            raise ValueError(
                f"expected rejection with no output for {name}, got status {status}"
            )
        return
    if status:
        raise ValueError(f"{task} rejected {name} with status {status}")
    if task == "timing":
        _, samples = protocol.unpack(output)
        if (
            len(samples) != protocol.REQUEST.unpack_from(packet)[3]
            or digest(output) != expected
        ):
            raise ValueError(f"timing mismatch for {name}")
    else:
        image = protocol.frame(output)
        if [*image[:-1], digest(image.rgba)] != expected:
            raise ValueError(f"GIF frame mismatch for {name}")


def check(programs, cases):
    stats = {"timelines": 0, "samples": 0, "draws": 0, "pixels": 0, "rejected": 0}
    for task, name, packet, expected in cases:
        run = subprocess.run(
            programs[task], check=False, input=packet, capture_output=True, timeout=30
        )
        if run.stderr:
            raise ValueError((name, run.stderr[:256]))
        verify(task, name, packet, expected, run.stdout, run.returncode)
        if expected is None:
            stats["rejected"] += 1
        elif task == "timing":
            stats["timelines"] += 1
            stats["samples"] += protocol.REQUEST.unpack_from(packet)[3]
        else:
            stats["draws"] += 1
            stats["pixels"] += expected[0] * expected[1]
    return stats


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
    ext = ".exe" if system == "windows" else ""
    prefix = ["qemu-aarch64-static"] if qemu else []
    programs = {p: [*prefix, folder / (p + ext)] for p in ("gif", "timing")}
    files = [root / name for name in ("protocol.py", "replay.py", "cases.json")]
    files.extend(command[-1] for command in programs.values())
    hashes = {path.name: digest(path.read_bytes()) for path in files}
    rows = json.loads((root / "cases.json").read_bytes())
    cases = (
        (task, name, b64decode(data, validate=True), expected)
        for task, name, data, expected in rows
    )
    stats = check(programs, cases)
    if stats != {
        "timelines": 159,
        "samples": 2080,
        "draws": 18,
        "pixels": 10996,
        "rejected": 37,
    }:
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
    result = json.dumps(replay(HERE, args.qemu), sort_keys=True)
    if args.receipt:
        args.receipt.write_bytes((result + "\n").encode())
    print(result)
