"""Assemble and verify an offline Todo proof bundle from six freshly built kits."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from rune.todo.app.build import compose
from .module_replay import require
from .program_replay import solver_path
from .todo_task_replay import CPUS, ROOT, SYSTEMS

CHECKERS = (
    "arithmetic_replay", "canvas_decode", "canvas_loops", "desktop_kits", "lean_replay", "module_replay",
    "program_decode", "program_logic", "program_replay",
    "stream_crc", "stream_decode", "stream_image", "stream_replay",
    "task_decode", "task_execution",
    "todo_canvas", "todo_clock", "todo_dispatch", "todo_edits", "todo_invariants", "todo_pointer", "todo_replay",
    "todo_reset", "todo_stream", "todo_task_replay", "todo_update",
)
PROOFS = ("BridgeCRC", "ByteCopy", "Stream", "StreamCRC", "StreamNative",
          "Todo", "TodoCanvas", "TodoClock", "TodoFocus", "TodoNative", "TodoRows", "TodoStream")
COMMON = ("todo.kn", "module.ksm", "replay.py", "LICENSE", "selftest.h", "draw.h", "storage.h", "cases.h")
PLATFORM = {
    "linux": ("host.c", "bridge.o"),
    "macos": ("host.m", "macos/host.m", "platform_link.py", "bundle.py", "bridge.o"),
    "windows": ("windows.c", "win32.h", "Todo.exe"),
}


def copy_kit(source, stage, cpu, system, program):
    name = f"{cpu}-{system}"
    folder = source / name
    destination = stage / "kits" / name
    manifest = (folder / "kit.json").read_bytes()
    kit = json.loads(manifest)
    names = COMMON + PLATFORM[system]
    require(kit["target"] == name and set(kit["inputs"]) == set(names), "different kit layout")
    for file in names:
        data = (folder / file).read_bytes()
        require(sha256(data).hexdigest() == kit["inputs"][file], f"changed kit input {name}/{file}")
        if file == "todo.kn":
            require(data == program, "task source differs from this checkout")
        target = destination / file
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(data)
    (destination / "kit.json").write_bytes(manifest)


def prepare(source, stage):
    program = compose().encode()
    paths = ["docs/todo-replay.json", "docs/proofs/Todo.json", "docs/proofs/TodoTask.json",
             "docs/downloads/todo/SHA256SUMS", "rune/LICENSE", "rune/todo/interaction.laws.kn",
             "rune/todo/spec.kn", "rune/todo/view.kn", "rune/todo/app/events.kn",
             "rune/todo/app/state.kn", "rune/todo/app/draw.kn"]
    paths.extend(f"tools/{name}.py" for name in CHECKERS)
    paths.extend(f"proofs/{name}.lean" for name in PROOFS)
    for cpu in CPUS:
        for system in SYSTEMS:
            paths.append(f"docs/downloads/todo/todo-{cpu}-{system}.zip")
            copy_kit(source, stage, cpu, system, program)
    for path in paths:
        (stage / path).parent.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(ROOT / path, stage / path)
    (stage / "tools/__init__.py").write_bytes(b"")
    shutil.copyfile(ROOT / "docs/todo-offline.md", stage / "README.md")


def verify(stage):
    # Execute only the copied checkers, independently of the working
    # directory and the user's Python search path. The kits are data.
    env = dict(os.environ, TMPDIR=str(stage.parent))
    env.pop("PYTHONPATH", None)
    env["PATH"] = os.pathsep.join([str(Path(solver_path()).parent), env["PATH"]])
    for args in (("tools.todo_task_replay", "kits", "--check", "--queries", "queries"),
                 ("tools.todo_replay",)):
        subprocess.run([sys.executable, "-B", "-s", "-m", *args], cwd=stage, env=env,
                       check=True, stdout=subprocess.DEVNULL, timeout=300)


def pack(stage, destination):
    entries = sorted(p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file())
    hashes = "".join(f"{sha256((stage / p).read_bytes()).hexdigest()}  {p}\n" for p in entries)
    with ZipFile(destination, "x", ZIP_DEFLATED) as archive:
        for name in ["SHA256SUMS", *entries]:
            info = ZipInfo("kern-todo/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            data = hashes.encode() if name == "SHA256SUMS" else (stage / name).read_bytes()
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(destination) as archive:
        require(archive.testzip() is None, "invalid archive")


def build(kits, output):
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp).resolve()
        stage = work / "source"
        prepare(kits, stage)
        verify(stage)
        product = work / "verified.zip"
        pack(stage, product)
        os.link(product, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.kits, args.output)
    print(sha256(args.output.read_bytes()).hexdigest(), args.output)


if __name__ == "__main__":
    main()
