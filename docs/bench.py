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

KIT = "72572685af22d5b9b4c2068f48632e87a9b9df8b23a7fbd5881c085a9e80a8f5"
NATIVE = "31e30f23ce7f643f84c471bc62593c1d5161c53a946db5c8ed3013fdef7d2444"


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
