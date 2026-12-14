"""Package the Kern Todo task with each platform's existing drawing and input code."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from native.stream import build as stream
from rune.hello.windows.build import link_host
from rune.todo.kits import SOURCE, SPEC, HELLO
from rune.todo.reference import cases
from rune.todo.pixels import desktop, motion
from rune.todo.pixels.build import table

HERE = Path(__file__).resolve().parent
TODO = HERE.parent
LAWS = TODO / "interaction.laws.kn"


def compose():
    # The same pure entry is a helper inside the task. Keep one copy of
    # each operation and its laws for both the published and live scene.
    view = SOURCE.read_text()
    if view.count("fn main(") != 1:
        raise ValueError("expected one Todo entry")
    return "\n".join([view.replace("fn main(", "fn scene("),
                      LAWS.read_text().replace("main(", "scene("),
                      *((HERE / file).read_text() for file in ("state.kn", "draw.kn", "events.kn"))])


def checked_task(work, cpu, pixels=False):
    src = work / "todo.kn"
    src.write_text(motion.attach(compose(), desktop.replace_once, table) if pixels else compose())
    for args in (["--spec", SPEC], ["--strict", "--laws", LAWS]):
        subprocess.run([stream.COMPILER, "check", SOURCE, "--target", cpu, *args], check=True)
    return stream.module(work, src, cpu)


def stage(work, folder, cpu, system, module, storage, entry, pixels=None):
    folder.mkdir()
    obj = stream.assemble(work, cpu, system, storage, entry, len(module), fast_crc=True)
    if pixels:
        obj = desktop.archive(folder, cpu, system, obj, pixels)

    def host(name):
        path = TODO / name
        return desktop.source(path, system) if pixels else path.read_text()

    for name in ("todo.kn", "module.ksm"):
        shutil.copyfile(work / name, folder / name)
    shutil.copyfile(HERE / "replay.py", folder / "replay.py")
    shutil.copyfile(TODO.parent / "LICENSE", folder / "LICENSE")
    shutil.copyfile(TODO / "selftest.h", folder / "selftest.h")
    shutil.copyfile(HERE / "draw.h", folder / "draw.h")
    (folder / "storage.h").write_text(f"#define TODO_STORAGE {storage}\n")
    (folder / "cases.h").write_text("".join(cases()))
    if system == "windows":
        header = "../hello/windows/win32.h"
        source = folder / "windows.c"
        source.write_text(host("windows.c").replace(header, "win32.h"))
        shutil.copyfile(HELLO / "windows/win32.h", folder / "win32.h")
        exe = folder / "Todo.exe"
        link_host(cpu, work, source, obj, exe, module="module.ksm")
        if pixels and exe.read_bytes().count((folder / "pixels.ksm").read_bytes()) != 1:
            raise ValueError("link changed the embedded pixel task")
    else:
        shutil.copyfile(obj, folder / ("bridge.a" if pixels else "bridge.o"))
        if system == "macos":
            (folder / "macos").mkdir()
            (folder / "macos/host.m").write_text('#include "../host.m"\n')
            (folder / "host.m").write_text(host("host.m"))
            linker = (HELLO / "macos/link.py").read_text()
            if pixels:
                linker = desktop.replace_once(linker, '"bridge.o"', '"bridge.a"')
            (folder / "platform_link.py").write_text(linker)
            shutil.copyfile(TODO / "replay.py", folder / "bundle.py")
        else:
            (folder / "host.c").write_text(host("host.c"))
    inputs = {p.relative_to(folder).as_posix(): sha256(p.read_bytes()).hexdigest()
              for p in sorted(folder.rglob("*")) if p.is_file()}
    record = dict(target=f"{cpu}-{system}", inputs=inputs)
    (folder / "kit.json").write_text(json.dumps(record, indent=2) + "\n")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("-o", type=Path, default=stream.ROOT / "build/todo-app")
    cli.add_argument("--target", choices=stream.TARGETS)
    cli.add_argument("--pixels", action="store_true", help="render the canvas in a second Kern task")
    args = cli.parse_args()
    dest = args.o.absolute()
    if dest.exists():
        cli.error("choose a fresh output directory")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)
        kits = work / "kits"
        kits.mkdir()
        for cpu in stream.CPUS:
            targets = [(key, os) for key, (arch, os) in stream.TARGETS.items()
                       if cpu == arch and args.target in (None, key)]
            if targets:
                task = checked_task(work, cpu, args.pixels)
                pixels = desktop.prepare(work, cpu) if args.pixels else None
                for target, system in targets:
                    stage(work, kits / target, cpu, system, *task, pixels=pixels)
        kits.rename(dest)


if __name__ == "__main__":
    main()
