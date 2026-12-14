"""Flip every bit independently in the modules from the two Linux Rune applications."""
import argparse
import json
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import unicorn

from native.desktop.build import CPUS, ROOT
from tests.bridge_crc import BridgeCRC

CASES = {
    "lights": ((0, 0, 0, 1, 0, 160, 116), 1),
    "todo": ((5, 3, 1, 0, 0, 0, 0), 104000),
}


def test(app, target, directory):
    name = f"{app}-{target}"
    if directory is None:
        with ZipFile(ROOT / "docs/downloads" / app / f"{name}.zip") as archive:
            obj = archive.read(f"{name}/bridge.o")
            module = archive.read(f"{name}/module.kpm")
    else:
        kit = directory / f"{app}-kit" / target
        obj = (kit / "bridge.o").read_bytes()
        module = (kit / "module.kpm").read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        source, text = Path(tmp)/"bridge.o", Path(tmp)/"code"
        source.write_bytes(obj)
        subprocess.run(["llvm-objcopy", "--only-section=.text", "-O", "binary", source, text], check=True)
        code = text.read_bytes()
    if code.count(module) != 1 or not code.endswith(module):
        raise ValueError("expected a single trailing module")
    args, expected = CASES[app]
    trials = BridgeCRC().check_corruption(target.removesuffix("-linux"), True, code,
                                          len(code)-len(module), True, args, expected)
    if trials != len(module)*8:
        raise ValueError("incomplete fault campaign")
    return {"app": app, "target": target, "bridge_sha256": sha256(obj).hexdigest(),
            "module_sha256": sha256(module).hexdigest(), "args": args, "result": expected,
            "single_bit_rejections": trials, "healthy_controls": 2}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kits", type=Path, help="directory containing lights-kit and todo-kit")
    args = parser.parse_args()
    for app in CASES:
        for cpu in CPUS:
            record = test(app, f"{cpu}-linux", args.kits)
            print(json.dumps(dict(record, unicorn=unicorn.__version__)), flush=True)
