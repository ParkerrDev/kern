"""Download the verified Language Index runner into an isolated local directory."""

import hashlib
import io
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

KIT = "a35398a7cc874eda303b79a4997f078f6c3607974b6bda696f2fc0d7b47737ae"
NATIVE = "25b159f8300a8c2d678936e5c9d5ac212f54505d68bf38acebf2e8ee65a65356"


def install(root, name, digest):
    url = "https://metal-lang.org/" + name + "?v=" + digest[:12]
    print("Installing", name, flush=True)
    data = subprocess.check_output(
        [
            "curl",
            "-q",
            "-fsSL",
            "--proto",
            "=https",
            "--max-time",
            "90",
            "--retry",
            "2",
            "--max-filesize",
            "16777216",
            url,
        ],
        stdin=subprocess.DEVNULL,
    )
    if hashlib.sha256(data).hexdigest() != digest:
        raise SystemExit(
            f"Checksum failed for {name}. Fetch the current command and retry."
        )
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(root)


def main():
    if sys.version_info < (3, 10) or sys.platform not in ("linux", "darwin"):
        raise SystemExit("Use Python 3.10+ on Linux, WSL2 or macOS.")
    home = (
        Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
        / "language-index"
    )
    home.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home) as folder:
        root = Path(folder)
        install(root, "bench-kit.zip", KIT)
        if sys.platform == "linux" and platform.machine() == "x86_64":
            install(root, "bench-linux.zip", NATIVE)
        args = [
            sys.executable,
            "-E",
            "-s",
            "-B",
            "-m",
            "evaluation.matched.local",
            "--results",
            str(Path.cwd()),
            *sys.argv[1:],
        ]
        raise SystemExit(subprocess.call(args, cwd=root))


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        raise SystemExit(f"Install failed. {error}") from None
