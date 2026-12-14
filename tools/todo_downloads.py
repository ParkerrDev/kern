"""Package reviewed Todo kits or check all published downloads in place."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

from native.desktop.build import ROOT, TARGETS
from rune.hello.replay import embedded
from rune.todo.kits import HELLO, HERE, SOURCE, SPEC
from rune.todo.reference import RECORD, REVISION, cases
from tools.lights_downloads import pack

SITE = ROOT / "docs/downloads/todo"
REPORT = ROOT / "docs/todo-replay.json"
REVIEWED = "eb0db40284b73244ef0238838d63d8fc1177f6b31203ac905bb383540e36a69a"
START = {
    "linux": "Install Clang, pkg-config and GTK 4 development files. Run python3 -B replay.py, then ./todo.",
    "macos": "Install Xcode command line tools. Run python3 -B replay.py, then open Todo.app.",
    "windows": "Run python -B replay.py with Python 3 to test the application. Open Todo.exe to run it.",
}


def digest(data):
    return sha256(data).hexdigest()


def archive(read, row, revision):
    name = row["target"]
    _, system = TARGETS[name]
    meta = read("kit.json")
    if digest(meta) != row["kit_sha256"]:
        raise ValueError(f"unreviewed kit for {name}")
    kit = json.loads(meta)
    inputs = kit.pop("inputs")
    if kit != {key: row[key] for key in ("target", "module_sha256", "source_sha256", "spec_sha256")}:
        raise ValueError(f"replay and manifest disagree for {name}")
    files = {path.name: path.read_bytes() for path in (SOURCE, SPEC, HERE / "replay.py", HERE.parent / "LICENSE")}
    files["verify.py"] = (HELLO / "replay.py").read_bytes()
    if system == "windows":
        image = files["Todo.exe"] = read("Todo.exe")
        if len(image) != row["bytes"] or digest(image) != row["image_sha256"]:
            raise ValueError(f"Windows executable changed for {name}")
    else:
        host = "host.c" if system == "linux" else "host.m"
        linker = "linux_link.py" if system == "linux" else "macos/link.py"
        files["platform_link.py"] = (HELLO / linker).read_bytes()
        for path in (host, "draw.h", "scene.h", "selftest.h"):
            files[path] = (HERE / path).read_bytes()
        if system == "macos":
            files["macos/host.m"] = b'#include "../host.m"\n'
        files["cases.h"] = "".join(cases()).encode()
        files["module.kpm"] = read("module.kpm")
        image = files["bridge.o"] = read("bridge.o")
        if digest(files["module.kpm"]) != row["module_sha256"]:
            raise ValueError(f"module changed for {name}")
    embedded(image, row["module_sha256"])
    if (inputs != {key: digest(data) for key, data in files.items()} or
            any(read(path) != data for path, data in files.items()) or
            inputs["view.kn"] != row["source_sha256"] or inputs["spec.kn"] != row["spec_sha256"]):
        raise ValueError(f"source or binary inputs changed for {name}")
    files["kit.json"] = meta
    files["README.txt"] = (f"Rune Todo for {name}\n\nUnsigned experimental kit.\n{START[system]}\n"
                           f"\nhttps://github.com/ParkerrDev/kern/tree/{revision}/rune/todo\n").encode()
    return pack(f"todo-{name}", files)


def desktop_sizes(kits=None, publish=False):
    data = REPORT.read_bytes()
    if digest(data) != REVIEWED:
        raise ValueError("Review the native Todo application receipts")
    report = json.loads(data)
    if (report["upstream"] != REVISION or report["fixture_sha256"] != digest(RECORD.read_bytes())
            or report["cases"] != len(list(cases()))):
        raise ValueError("upstream Todo scenarios changed")
    outputs, sizes, modules = {}, {}, {}
    for row in report["results"]:
        target = row["target"]
        cpu, _ = TARGETS[target]
        module = modules.setdefault(cpu, row["module_sha256"])
        if (row["scene"] != "passed" or target in sizes or row["bytes"] <= 0 or
                module != row["module_sha256"] or not re.fullmatch("[a-f0-9]{64}", row["image_sha256"])):
            raise ValueError(f"invalid Todo application receipt for {target}")
        sizes[target] = row["bytes"]
        filename = f"todo-{target}.zip"
        if kits is None:
            with ZipFile(SITE / filename) as package:
                outputs[filename] = archive(lambda path, target=target: package.read(f"todo-{target}/{path}"), row, report["revision"])
        else:
            outputs[filename] = archive(lambda path, target=target: (kits / target / path).read_bytes(), row, report["revision"])
    if sizes.keys() != TARGETS.keys():
        raise ValueError("incomplete Todo replay")
    outputs["SHA256SUMS"] = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(outputs.items())).encode()
    if publish:
        SITE.mkdir(exist_ok=True)
    for name, data in outputs.items():
        path = SITE / name
        if publish:
            path.write_bytes(data)
        elif path.read_bytes() != data:
            raise ValueError(f"stale Todo download {path}")
    return sizes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path, nargs="?")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.kits is None and not args.check:
        parser.error("supply a directory of six tested kits to publish")
    print(desktop_sizes(args.kits, not args.check))
