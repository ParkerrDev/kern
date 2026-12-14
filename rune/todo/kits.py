"""Build checked Todo modules and package all six native hosts on Linux."""
import argparse
import json
import shutil
import tempfile
from hashlib import sha256
from pathlib import Path

from native.desktop.build import CPUS, ROOT, module_object
from rune.hello.windows.build import link_host
from rune.todo.reference import cases

HERE = Path(__file__).resolve().parent
HELLO = HERE.parent / "hello"
SOURCE, SPEC = HERE / "view.kn", HERE / "spec.kn"


def prepare(folder, cpu, system):
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=folder.parent) as tmp:
        work = Path(tmp)
        bridge, arity = module_object(work, SOURCE, SPEC, cpu, system, fast_crc=True)
        if arity != 7:
            raise ValueError("expected seven arguments to Todo")
        module = work / "module.kpm"
        payload = module.read_bytes()
        (work / "cases.h").write_text("".join(cases()))
        if system == "windows":
            link_host(cpu, work, HERE / "windows.c", bridge, folder / "Todo.exe")
        else:
            shutil.copyfile(work / "cases.h", folder / "cases.h")
            for name in ("scene.h", "draw.h", "selftest.h"):
                shutil.copyfile(HERE / name, folder / name)
            shutil.copyfile(bridge, folder / "bridge.o")
            shutil.copyfile(module, folder / "module.kpm")
            if system == "macos":
                (folder / "macos").mkdir()
                # Keep the source beside the shared headers on all platforms.
                shutil.copyfile(HERE / "host.m", folder / "host.m")
                (folder / "macos/host.m").write_text('#include "../host.m"\n')
                linker = HELLO / "macos/link.py"
            else:
                shutil.copyfile(HERE / "host.c", folder / "host.c")
                linker = HELLO / "linux_link.py"
            shutil.copyfile(linker, folder / "platform_link.py")
    shutil.copyfile(HELLO / "replay.py", folder / "verify.py")
    shutil.copyfile(HERE / "replay.py", folder / "replay.py")
    shutil.copyfile(HERE.parent / "LICENSE", folder / "LICENSE")
    for path in SOURCE, SPEC:
        shutil.copyfile(path, folder / path.name)
    inputs = {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).hexdigest()
              for p in sorted(folder.rglob("*")) if p.is_file()}
    record = {"target": f"{cpu}-{system}", "module_sha256": sha256(payload).hexdigest(),
              "source_sha256": inputs[SOURCE.name], "spec_sha256": inputs[SPEC.name],
              "inputs": inputs}
    (folder / "kit.json").write_text(json.dumps(record, indent=2) + "\n")
    return record["module_sha256"]


def stage(root):
    for cpu in CPUS:
        hashes = set()
        for system in ("linux", "macos", "windows"):
            target = f"{cpu}-{system}"
            digest = prepare(root / target, cpu, system)
            hashes.add(digest)
            print(target, digest, flush=True)
        if len(hashes) != 1:
            raise ValueError(f"platforms disagree on the {cpu} Kern module")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-o", type=Path, default=ROOT / "build/todo")
    args = parser.parse_args()
    if args.o.exists():
        parser.error(f"choose a new output directory, {args.o} already exists")
    args.o.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.o.parent) as tmp:
        kits = Path(tmp) / "kits"
        stage(kits)
        kits.rename(args.o)


if __name__ == "__main__":
    main()
