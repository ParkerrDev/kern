"""Run the public console cases on the machine that owns the target OS."""
from hashlib import sha256
import csv
import json
from pathlib import Path
import platform
import subprocess
import sys

PROGRAMS = {"clamp": 15, "interval": 13, "median": 13, "odd": 15, "lights": 15,
            "vote-bits": 17, "mask": 17}


def replay(directory, expected, prefix=(), index=None):
    data = (directory / "cases.json").read_bytes()
    pack = json.loads(data)
    if pack["target"] != expected:
        raise ValueError(f"expected {expected}, found {pack['target']}")
    suffix = ".exe" if expected.endswith("-windows") else ""
    sizes = {name + suffix: count for name, count in PROGRAMS.items()}
    programs = pack["programs"]
    if len(programs) != len(sizes) or {p["name"]: len(p["cases"]) for p in programs} != sizes:
        raise ValueError("unexpected programs or case counts")
    if index is not None:
        with index.open(newline="") as stream:
            rows = [row for row in csv.DictReader(stream) if row["target"] == expected]
        if (len(rows) != len(sizes) or {row["program"] for row in rows} != sizes.keys()
                or {row["cases_sha256"] for row in rows} != {sha256(data).hexdigest()}):
            raise ValueError("cases disagree with the build record")
    count = 0
    for program in programs:
        image = directory / program["name"]
        data = image.read_bytes()
        if len(data) != program["bytes"] or sha256(data).hexdigest() != program["sha256"]:
            raise ValueError(f"changed program {image.name}")
        for args, status, answer in program["cases"]:
            result = subprocess.run([*prefix, str(image), *map(str, args)], capture_output=True, timeout=10)
            want = b"" if answer is None else f"{answer}\n".encode()
            if (result.returncode, result.stdout, result.stderr) != (status, want, b""):
                raise AssertionError((image.name, args, status, want, result))
            count += 1
    return count


if __name__ == "__main__":
    cpu = {"AMD64": "x86_64", "ARM64": "aarch64", "arm64": "aarch64"}.get(
        platform.machine(), platform.machine())
    os_name = {"darwin": "macos", "linux": "linux", "win32": "windows"}[sys.platform]
    target = cpu + "-" + os_name
    folder = Path(__file__).resolve().parent
    index = folder.parent / "desktop.csv"
    checked = replay(folder, target, index=index if index.exists() else None)
    print(json.dumps(dict(target=target, passed=checked, system=platform.release(),
                          cases_sha256=sha256((folder / "cases.json").read_bytes()).hexdigest())))
