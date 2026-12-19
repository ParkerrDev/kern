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

KIT = "4b6f4f420aa49595f4d173fd3687eaa05164fb139b2078e3dc6ed34d9c1bef9b"
NATIVE = "a9a371f151714722d2b3dd8bb3cbe8fe71291456a77ca7e984831e683cc6f765"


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
