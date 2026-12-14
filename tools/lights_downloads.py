"""Package the reviewed Lights workflow artifacts for the project site."""
import argparse
import io
import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs/downloads/lights"
HELLO = ROOT / "rune/hello"
START = {
    "linux": "Install Clang, pkg-config and GTK 4 development files. Run python3 -B replay.py, then ./lights.",
    "macos": "Install Xcode command line tools. Run python3 -B replay.py, then open Lights.app.",
    "windows": "Run python -B replay.py with Python 3 to test the application. Open Lights.exe to run it.",
}


def archive(root, receipt, revision):
    name = receipt["target"]
    system = name.split("-")[1]
    folder = root / name
    files = {"replay.py": (HELLO / "replay.py").read_bytes(), "kit.json": (folder / "kit.json").read_bytes()}
    metadata = {key: receipt[key] for key in ("target", "module_sha256", "source_sha256", "spec_sha256")}
    if json.loads(files["kit.json"]) != metadata or receipt["scene"] != "passed":
        raise ValueError(f"kit does not match the replay for {name}")
    if system == "windows":
        files["Lights.exe"] = (folder / "Lights.exe").read_bytes()
        if sha256(files["Lights.exe"]).hexdigest() != receipt["image_sha256"]:
            raise ValueError(f"changed executable for {name}")
    else:
        host = "host.c" if system == "linux" else "macos/host.m"
        linker = "linux_link.py" if system == "linux" else "macos/link.py"
        files["link.py"] = (HELLO / linker).read_bytes()
        for path in (host, "scene.h", "selftest.h"):
            files[path] = (HELLO / path).read_bytes()
        for path in ("lights.kn", "bridge.o", "module.kpm"):
            files[path] = (folder / path).read_bytes()
        if (sha256(files["lights.kn"]).hexdigest() != receipt["source_sha256"] or
                sha256(files["module.kpm"]).hexdigest() != receipt["module_sha256"] or
                files["bridge.o"].count(files["module.kpm"]) != 1):
            raise ValueError(f"changed scene for {name}")
    for path, data in files.items():
        if data != (folder / path).read_bytes():
            raise ValueError(f"unexpected input for {name}/{path}")
    files["LICENSE"] = (ROOT / "rune/LICENSE").read_bytes()
    files["README.txt"] = (f"Rune Lights for {name}\n\nUnsigned experimental kit.\n{START[system]}\n"
                           f"\nhttps://github.com/ParkerrDev/kern/tree/{revision}/rune\n").encode()
    return pack(f"lights-{name}", files)


def pack(directory, files):
    stream = io.BytesIO()
    with ZipFile(stream, "w", ZIP_STORED) as package:
        for path, data in sorted(files.items()):
            info = ZipInfo(f"{directory}/{path}")
            info.external_attr = 0o100644 << 16
            package.writestr(info, data)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = json.loads((ROOT / "docs/lights-replay.json").read_bytes())
    outputs = {f"lights-{row['target']}.zip": archive(args.kits, row, report["revision"])
               for row in report["results"]}
    if len(outputs) != 6:
        parser.error("expected six different Lights kits")
    outputs["SHA256SUMS"] = "".join(f"{sha256(data).hexdigest()}  {name}\n"
                                    for name, data in sorted(outputs.items())).encode()
    if not args.check:
        SITE.mkdir(exist_ok=True)
    for name, data in outputs.items():
        if args.check:
            if (SITE / name).read_bytes() != data:
                parser.error(f"stale {name}")
        else:
            (SITE / name).write_bytes(data)


if __name__ == "__main__":
    main()
