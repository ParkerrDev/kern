"""Offline comparison against complete playback responses from Rune."""

import argparse
import json
import platform
import subprocess
import sys
from base64 import b64decode
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def verify(name, expected, output, status):
    if expected is None:
        if status != 64 or output:
            raise ValueError(f"{name} should fail without partial output")
    elif status or sha256(output).hexdigest() != expected:
        raise ValueError(f"playback differs for {name}, exit {status}")


def replay(root, qemu=False):
    machine = platform.machine().lower()
    cpu = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"darwin": "macos", "win32": "windows", "linux": "linux"}[sys.platform]
    if qemu:
        if (cpu, system) != ("x86_64", "linux"):
            raise ValueError("QEMU replay expects x86-64 Linux")
        cpu = "aarch64"
    target = f"{cpu}-{system}"
    program = root / target / ("playback.exe" if system == "windows" else "playback")
    command = ["qemu-aarch64-static", program] if qemu else [program]
    probes = json.loads((root / "cases.json").read_bytes())
    passed = rejected = 0
    for name, data, expected in probes:
        run = subprocess.run(
            command,
            input=b64decode(data, validate=True),
            check=False,
            capture_output=True,
            timeout=30,
        )
        if run.stderr:
            raise ValueError(f"unexpected stderr for {name}")
        verify(name, expected, run.stdout, run.returncode)
        if expected is None:
            rejected += 1
        else:
            passed += 1
    if (passed, rejected) != (186, 46):
        raise ValueError("incomplete playback replay")
    return {
        "target": target,
        "qemu": qemu,
        "matched": passed,
        "rejected": rejected,
        "sha256": sha256(program.read_bytes()).hexdigest(),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--qemu", action="store_true")
    print(json.dumps(replay(ROOT, cli.parse_args().qemu), sort_keys=True))
