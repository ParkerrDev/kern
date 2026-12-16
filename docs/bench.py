"""Download the verified Language Index runner into an isolated local directory."""

import hashlib
import io
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

KIT = "633dbc6d483f4ecfd504042ff39be3b5ea7561d0522df5427235d86f921f5688"
NATIVE = "6823520545c5e359f1a719f9a9c9b26b11638b8574cb60d5b4e5f6c0e2908835"


def install(root, name, digest):
    url = "https://metal-lang.org/" + name + "?v=" + digest[:12]
    print("Installing", name, flush=True)
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(16 * 1024 * 1024)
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
    except (OSError, zipfile.BadZipFile) as error:
        raise SystemExit(f"Install failed. {error}") from None
