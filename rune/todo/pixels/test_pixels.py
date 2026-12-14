"""Compare complete native Todo frames to independent scalar reference hashes."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from blake3 import blake3
from PIL import Image

from native.stream import build as stream
from rune.hello.windows.test import replay as windows
from rune.todo.app import replay
from rune.todo.checksum_cases import ARENA, machine
from rune.todo.test_app import oracle, run
from tests import desktop_abi as abi
from .build import FRAME, MAX_INPUT
from .reference import DRAW, FRAMES, ITEM, REVISION, cases, traces


def rgba(bgra):
    data = bytearray(bgra)
    data[::4], data[2::4] = bgra[2::4], bgra[::4]
    return data


def damaged(host, task):
    off = host.index(task)+32
    return host[:off] + bytes([host[off]^1]) + host[off+1:]


def malformed(full):
    bg = ITEM.pack(0, 0, 0, 360, 240, 0, 0x121314, b"")
    clip = ITEM.pack(3, 24, 40, 312, 149, 0, 0, b"")
    restore = ITEM.pack(4, 0, 0, 0, 0, 0, 0, b"")

    def canvas(*items):
        return struct.pack("<I", len(items))+b"".join(items)

    yield from (b"", b"\xff", bytes(4), bytes(64), full[:-1], full+b"\0",
                canvas(clip, restore), canvas(bg, restore), canvas(bg, clip),
                canvas(bg, clip, clip, restore, restore), canvas(bg, clip, restore, restore),
                canvas(bg, ITEM.pack(3, 0, -1, 4, 4, 0, 0, b""), restore))
    for offset, value in [(0, 94), (0, 0xffffffff), (4, 9), (8, 1), (12, 1),
                          (16, 359), (20, 239), (24, 1), (28, 1 << 24), (60, 1),
                          (64, 5), (76, 361), (80, 241), (84, 13), (88, 0xffffffff)]:
        data = bytearray(full)
        struct.pack_into("<I", data, offset, value)
        yield bytes(data)
    for text in (b"Todo ", b"Todo 0", b"Todo 3", b"Todo 04", b"Todo -1", b"Todo 4x",
                 b"Todo 4294967296", b"Todo 10000000000", b"Todo 4\0bad", b"Remove",
                 b"Write the view!", b"?"*32, b"Todo "+b"9"*27):
        yield canvas(bg, ITEM.pack(1, 64, 50, 202, 16, 0, 0, text))


class Pixels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.kits = cls.work / "kits"
        subprocess.run([sys.executable, "-B", "-m", "rune.todo.app.build", "--pixels",
                        "-o", cls.kits], check=True, timeout=90)
        cls.canvases = dict(cases(oracle(cls.work)))
        cls.hashes = json.loads(FRAMES.read_bytes())
        cls.commands = {}
        for cpu in stream.CPUS:
            root = cls.kits / f"{cpu}-linux"
            for name, module, cap, limit in (("todo", "module", 65536, 65536),
                                             ("pixels", "pixels", MAX_INPUT+1, FRAME)):
                exe = cls.work / f"{cpu}-{name}"
                stream.build(root / (name+".kn"), exe, cpu+"-linux",
                             input_limit=cap, output_limit=limit)
                if exe.read_bytes().count((root / (module+".ksm")).read_bytes()) != 1:
                    raise ValueError("standalone and desktop tasks disagree")
                cls.commands[cpu, name] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]

    def test_frames(self):
        self.assertEqual(self.hashes["revision"], REVISION)
        expected = self.hashes["frames"]
        self.assertEqual(self.canvases.keys(), expected.keys())
        events = dict(traces())
        for name, canvas in self.canvases.items():
            self.assertEqual(sha256(canvas).hexdigest(), expected[name]["canvas_sha256"])
            for cpu in stream.CPUS:
                with self.subTest(name=name, cpu=cpu):
                    if name in events:
                        data = run(self.commands[cpu, "todo"], events[name]+DRAW)
                        self.assertEqual(data[-len(canvas):], canvas)
                    frame = run(self.commands[cpu, "pixels"], canvas)
                    self.assert_frame(name, frame)

    def assert_frame(self, name, frame):
        self.assertEqual(len(frame), FRAME)
        self.assertEqual(blake3(rgba(frame)).hexdigest(), self.hashes["frames"][name]["rgba_blake3"])

    def test_bad_input(self):
        self.assertEqual(len(self.canvases["crowded"]), MAX_INPUT)
        for cpu in stream.CPUS:
            for i, data in enumerate(malformed(self.canvases["crowded"])):
                with self.subTest(cpu=cpu, case=i):
                    p = subprocess.run(self.commands[cpu, "pixels"], input=data,
                                       capture_output=True, timeout=8)
                    self.assertEqual((p.returncode, len(p.stdout)), (64, 0))

    def test_linux(self):
        kit = self.kits / "x86_64-linux"
        self.assertIn("pixels_sha256", replay.replay(kit))
        exe = kit / "todo"
        for mode, name in (("default", "initial"), ("timed", "timed")):
            png = self.work / (name+".png")
            subprocess.run([exe, "--scene", mode, "--snap", png], check=True, timeout=10)
            with Image.open(png) as image:
                self.assertEqual(image.size, (720, 480))
                frame = run(self.commands["x86_64", "pixels"], self.canvases[name])
                original = Image.frombytes("RGBA", (360, 240), bytes(rgba(frame)))
                expected = original.resize(image.size, Image.Resampling.NEAREST)
                self.assertTrue(image.convert("RGBA").tobytes() == expected.tobytes())
        changed = self.work / "damaged"
        changed.write_bytes(damaged(exe.read_bytes(), (kit / "pixels.ksm").read_bytes()))
        changed.chmod(0o700)
        self.assertEqual(subprocess.run([changed, "--test"], timeout=10).returncode, 65)
        with self.assertRaisesRegex(ValueError, "embedded task"):
            replay.verify(kit, changed)

    def test_windows(self):
        for cpu in stream.CPUS:
            kit = self.kits / f"{cpu}-windows"
            exe = kit / "Todo.exe"
            replay.verify(kit, exe)
            data = exe.read_bytes()
            cmd = '"Todo.exe" /test'
            self.assertEqual(windows(cpu, data, cmd), 0)
            changed = damaged(data, (kit / "pixels.ksm").read_bytes())
            self.assertEqual(windows(cpu, changed, cmd), 65)

    def test_macos(self):
        for cpu in stream.CPUS:
            kit = self.kits / f"{cpu}-macos"
            symbols = subprocess.check_output(["llvm-nm", "-g", kit / "bridge.a"], text=True)
            for entry in ("_kern_stream", "_kern_pixels"):
                self.assertEqual(symbols.count(" T "+entry+"\n"), 1)
            obj = subprocess.check_output(["llvm-ar", "p", kit / "bridge.a", "pixels.o"])
            task = (kit / "pixels.ksm").read_bytes()
            self.assertEqual(obj.count(task), 1)
            self.assertEqual(obj[104:110], b"__text")
            start, = struct.unpack_from("<I", obj, 152)
            code = obj[start:obj.index(task, start)+len(task)]
            self.macos_call(cpu, code, task, FRAME, 0)
            self.macos_call(cpu, code, task, FRAME-1, 2)
            self.macos_call(cpu, damaged(code, task), task, FRAME, 65)

    def macos_call(self, cpu, code, task, cap, status):
        size, = struct.unpack_from("<I", task, 8)
        vm, reg, pc, sp, saved = machine(cpu, "macos", code, size)
        page = abi.PAGE
        vm.mem_map(abi.INPUT+page, page, abi.RW)
        vm.mem_map(abi.OUTPUT+page, FRAME//page*page, abi.RW)
        data = self.canvases["crowded"]
        vm.mem_write(abi.INPUT, data)
        poison = b"\xa5"*(FRAME+16)
        vm.mem_write(abi.OUTPUT, poison)
        vm.mem_write(ARENA+32, struct.pack("<6Q", abi.INPUT, len(data), 0, abi.OUTPUT+8, cap, 0))
        before = [vm.reg_read(reg(r)) for r in saved]
        arm = cpu == "aarch64"
        vm.reg_write(reg("X0" if arm else "RDI"), ARENA)
        vm.emu_start(abi.CODE, abi.RETURN, timeout=10_000_000)
        self.assertEqual(vm.reg_read(pc), abi.RETURN)
        self.assertEqual(vm.reg_read(sp), abi.TOP)
        self.assertEqual(vm.reg_read(reg("X0" if arm else "RAX")), status)
        self.assertEqual([vm.reg_read(reg(r)) for r in saved], before)
        consumed, = struct.unpack("<Q", vm.mem_read(ARENA+48, 8))
        written, = struct.unpack("<Q", vm.mem_read(ARENA+72, 8))
        self.assertEqual(consumed, 0 if status == 65 else len(data))
        self.assertEqual(written, 0 if status else FRAME)
        out = vm.mem_read(abi.OUTPUT, len(poison))
        if status:
            self.assertTrue(out == poison)
        else:
            self.assertEqual(out[:8]+out[-8:], poison[:16])
            self.assert_frame("crowded", out[8:-8])
