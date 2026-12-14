"""Replay the Windows entry point and both linked AppKit bridges on Linux."""
import argparse
import struct
import tempfile
from pathlib import Path

from native.desktop.build import CPUS
from rune.hello.macos import link
from rune.hello.windows.test import replay
from rune.todo.replay import appkit
from tests.desktop_abi import DesktopABI


def windows(folder, cpu):
    data = (folder / "Todo.exe").read_bytes()
    command = '"Rune Todo.exe" /test'
    if replay(cpu, data, command) != 0 or replay(cpu, data, command+" x") != 64:
        raise ValueError("Windows scene replay or command line failed")
    changed = bytearray(data)
    changed[data.index(b"KPM1")+32] ^= 1
    if replay(cpu, changed, command) != 65:
        raise ValueError("Windows scene accepted a changed module")


def macos(folder, cpu):
    with tempfile.TemporaryDirectory() as tmp:
        appkit(Path(tmp), cpu, MacLink(folder))
        image = (Path(tmp) / "Todo.app/Contents/MacOS/Todo").read_bytes()
    obj = (folder / "bridge.o").read_bytes()
    module = (folder / "module.kpm").read_bytes()
    text, = struct.unpack_from("<I", obj, 32+72+48)
    prefix = obj.index(module, text) - text
    start = image.index(module)-prefix
    code = image[start:start+prefix+len(module)]
    if not code.startswith(obj[text:text+16]) or image.count(module) != 1:
        raise ValueError("linked AppKit bridge or embedded module changed")
    abi = DesktopABI()
    for args, expected in [((0, 3, 1, 3, 0, 6, 0), 4), ((5, 3, 1, 0, 0, 0, 0), 104000),
                           ((7, 3, 0, 36, 50, 0, 0), 0), ((8, 3, -1, -1, 0, 0, 0), 7),
                           ((14, 6, 0, 10000, 0, 0, 0), 5907)]:
        abi.call(cpu, "macos", code, args, expected)
    changed = bytearray(code)
    changed[-1] ^= 1
    abi.call(cpu, "macos", bytes(changed), args, None, 65)


class MacLink:
    def __init__(self, folder):
        self.folder = folder

    def compile_app(self, _root, machine, app, binary):
        link.compile_app(self.folder, machine, app, binary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kits", type=Path)
    args = parser.parse_args()
    for cpu in CPUS:
        windows(args.kits / f"{cpu}-windows", cpu)
        macos(args.kits / f"{cpu}-macos", cpu)
        print(f"{cpu} Windows and macOS replays passed")
