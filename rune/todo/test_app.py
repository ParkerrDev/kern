"""Replay the stateful Todo task against the original scene and the upstream captures."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

import unicorn as uc

from native.stream import build as stream
from rune.hello.linux_link import link
from rune.hello.windows.test import replay as windows
from rune.todo.app import build, replay
from rune.todo.reference import CASES
from tests import desktop_abi as abi
from tests.program_replay import seal
from tools import todo_task_replay as model
from tools.program_decode import decode
from tools.program_replay import Counterexample
from tools.todo_replay import KIT_HASH, references

DRAW = (10, 0, 0, 0)
ROWS = (11, 0, 0, 0)
INIT = (0, 0, 0, 0)
EVENT = struct.Struct("<4i")
INFO = struct.Struct("<14i")
ROW = struct.Struct("<IIq")


def trace():
    # All original tap sequences, with frames between halves of a click.
    for mode in (0, 1):
        for taps in CASES.values():
            yield 0, mode, 0, 0
            for x, y in taps:
                yield 1, x, y, 0
                yield DRAW
                yield 3, x, y, 0
                yield DRAW
    rng = random.Random(81672)
    for mode in (0, 1):
        yield 0, mode, 0, 0
        yield 1, 44, 98, 1
        yield 9, 1, 0, 1
        yield 3, 44, 98, 1
        yield 9, 4, 0, 1
        for _ in range(28):
            yield 6, 0, 0, 1
        # Wrap the exit ring, keep drawing while several rows fade together.
        for _ in range(20):
            yield 9, 1, 0, 1
            yield DRAW
        yield ROWS
        for i in range(17):
            yield 7, 16667, 0, 0
            yield DRAW
        for _ in range(250):
            animate = rng.randrange(2)
            x = rng.choice([0, 35, 36, 44, 51, 52, 300, 323, 324, 359])
            y = rng.choice([39, 50, 58, 64, 65, 99, 138, 171, 205, 239])
            yield rng.choice([1, 2, 3, 8]), x, y, animate
            yield rng.choice([(4, 0, 0, 0), (5, rng.randint(-150, 150), 0, 0),
                              (6, rng.randint(-1, 1), 0, animate),
                              (7, rng.randrange(1000001), rng.randrange(1000000), 0),
                              (9, rng.randrange(14), 0, animate)])
            yield DRAW
        yield ROWS


def pack(events):
    return b"".join(EVENT.pack(*ev) for ev in events)


def oracle(work):
    # Keep the reference independent of the new compiler's output.
    name = "todo-x86_64-linux"
    root = stream.ROOT / "docs/downloads/todo"
    sums = (root / "SHA256SUMS").read_bytes()
    if sha256(sums).hexdigest() != KIT_HASH:
        raise ValueError("unreviewed Todo kit list")
    data = (root / f"{name}.zip").read_bytes()
    if f"{sha256(data).hexdigest()}  {name}.zip" not in sums.decode().splitlines():
        raise ValueError("reference archive changed")
    with ZipFile(BytesIO(data)) as archive:
        for header in ("draw.h", "scene.h"):
            if (build.TODO / header).read_bytes() != archive.read(f"{name}/{header}"):
                raise ValueError("reference scene differs from the public kit")
        prior = work / "prior"
        prior.mkdir()
        for file in ("host.c", "cases.h", "draw.h", "scene.h", "selftest.h", "bridge.o", "module.kpm"):
            (prior / file).write_bytes(archive.read(f"{name}/{file}"))
    exe = work / "oracle"
    subprocess.run(["clang", "-std=c11", "-Wall", "-Werror", "-O2",
                    build.HERE / "reference.c", prior / "bridge.o", "-o", exe], check=True)
    return exe


def run(cmd, data):
    return subprocess.run(cmd, input=data, capture_output=True, timeout=45, check=True).stdout


class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.oracle = oracle(cls.work)
        cls.kits = cls.work / "kits"
        subprocess.run([sys.executable, "-B", "-m", "rune.todo.app.build", "-o", cls.kits],
                       check=True, timeout=90)
        cls.commands = {}
        for cpu in stream.CPUS:
            kit = cls.kits / f"{cpu}-linux"
            exe = cls.work / cpu
            stream.build(kit / "todo.kn", exe, cpu + "-linux", input_limit=2<<20, output_limit=20<<20)
            replay.verify(kit, exe)
            cls.commands[cpu] = [exe] if cpu == "x86_64" else ["qemu-aarch64-static", exe]

    def test_native_model(self):
        out = self.work / "task-queries"
        report = model.check(self.kits, out)
        self.assertEqual(report, json.loads(model.REPORT.read_bytes()))
        self.assertEqual([(row["functions"], row["tables"]) for row in report["models"]],
                         [(14, 5), (14, 5)])

        for record in report["models"]:
            edit = record["edit"]
            self.assertEqual(edit["block_bytes"], 1 if record["cpu"] == "x86_64" else 16)
            self.assertEqual(len(edit["queries"]), 10)
            for path, expected in edit["queries"].items():
                self.assertEqual(sha256((out / path).read_bytes()).hexdigest(), expected)

    def test_edit_frame(self):
        for record in json.loads(model.REPORT.read_bytes())["models"]:
            cpu = record["cpu"]
            image = model.embedded(self.kits, cpu)
            for slot in (-1, 0, 1, 2, 5, 8, 11, 12, 13, 14):
                for animate in (0, 1):
                    with self.subTest(cpu=cpu, slot=slot, animate=animate):
                        self.check_edit_frame(image, cpu, record["edit"], slot, animate)

    def check_edit_frame(self, image, cpu, edit, slot, animate):
        # Start at exactly the checked PC. Seed every byte outside the live
        # records, including unused exit fields, with a nonzero canary.
        _, _, size, _, _, _ = stream.HEADER.unpack_from(image)
        vm, reg, pc, _, status, _ = abi.caller(cpu, "linux", ())
        page, arena = abi.PAGE, 5 << 32
        vm.mem_map(arena, (size+page-1)//page*page, abi.RW)
        vm.mem_map(abi.CODE-page, (1+(len(image)+page-1)//page)*page,
                   uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        vm.mem_write(abi.CODE, image)
        vm.reg_write(reg("X26" if cpu == "aarch64" else "R15"), arena)
        if cpu == "aarch64":
            vm.reg_write(reg("X28"), abi.TOP)
        vm.mem_write(abi.TOP, struct.pack("<2q", animate, slot))
        rows = [(i+10, int(i in (0, 2)), 3*i) for i in range(6)]
        expected = bytearray(b"\xa5"*size)
        for i, row in enumerate(rows):
            ROW.pack_into(expected, 152+16*i, *row)
        struct.pack_into("<7q", expected, 0x1020a0, 6, 2, 100, 1, 0, -1, 1)
        struct.pack_into("<5q", expected, 0x1020f0, 125000, -1200, 104000, 95000, 9)
        struct.pack_into("<3q", expected, 0x102138, 27, 0, 15)
        vm.mem_write(arena, bytes(expected))
        if 0 <= slot <= 13:
            self.apply_edit(expected, rows, slot, animate)
        vm.emu_start(abi.CODE + edit["activate_entry"], abi.RETURN, count=100000)
        self.assertEqual(vm.reg_read(reg(pc)), abi.RETURN)
        self.assertEqual(vm.reg_read(reg(status)), 0)
        actual = vm.mem_read(arena, size)
        if actual != expected:
            i = next(i for i in range(size) if actual[i] != expected[i])
            self.fail(f"arena first differs at {i:#x}, got {actual[i]}, expected {expected[i]}")

    @staticmethod
    def apply_edit(expected, rows, slot, animate):
        i = slot // 2
        if slot == 12:
            rows.append((100, 0, 27 if animate else 0))
        elif slot < 12 and slot % 2:
            key, mark, _ = rows.pop(i)
            if animate:
                at = 152 + 65536*16 + 15*32
                struct.pack_into("<II", expected, at, key, mark)
                struct.pack_into("<2q", expected, at+16, 40*(i+1), 42)
                struct.pack_into("<q", expected, 0x102148, 0)
        elif slot < 12:
            key, mark, born = rows[i]
            rows[i] = key, 1-mark, born
        if animate and (slot == 12 or (slot < 12 and slot % 2)):
            struct.pack_into("<q", expected, 0x102140, 42)
        for j, row in enumerate(rows):
            ROW.pack_into(expected, 152+16*j, *row)
        focus = {11: 10, 12: 14}.get(slot, slot)
        offset = max(0, 40*(focus//2)-113) if focus < 2*len(rows) else 0
        done = sum(r[1] for r in rows)
        struct.pack_into("<6q", expected, 0x1020a0, len(rows), done,
                         100 + int(slot == 12), int(slot != 13), offset, focus)
        goal = 312000*done//len(rows)
        if not animate:
            struct.pack_into("<5q", expected, 0x1020f0, goal, 0, goal, 95000, 15)
        elif slot != 13:
            struct.pack_into("<5q", expected, 0x1020f0, 125000, 0, goal, 125000, 0)

    def test_edit_instructions(self):
        # Mutate the scaled extent, direction, transfer, loop, helper call
        # and the call to remove_row. The pure functions remain identical.
        refs = references(build.SPEC.read_bytes())
        addresses = [(0x273f, 0x27d5, 0x27d7, 0x27d9, 0x280d, 0x2e0c),
                     (0x3868, 0x3964, 0x3974, 0x397c, 0x39e0, 0x43bc)]
        for cpu, ref, positions in zip(model.CPUS, refs, addresses, strict=True):
            data = model.embedded(self.kits, cpu)
            for pc in positions:
                image = bytearray(data)
                image[pc] ^= 1
                forged = seal(bytes(image))
                with self.subTest(cpu=cpu, pc=pc):
                    model.match_model(forged, ref)
                    with self.assertRaises(ValueError):
                        model.match(forged, ref)

    def test_edit_meaning(self):
        # Each replacement is a legal encoding with the same instruction
        # boundaries. Only the last one preserves the postcondition.
        variants = [
            ((0x275d, 1, 2), (0x389c, 32, 64), "safety"),      # shift from i+2
            ((0x2e7c, 160, 168), (0x446d, 20, 21), "state"),    # count into completed
            ((0x2e61, 156, 152), (0x443c, 130, 2), "state"),    # toggle into key
            ((0x256c, 15, 14), (0x35bc, 224, 192), "state"),    # wrong exit time
            ((0x245a, 15, 14), (0x3404, 224, 192), "state"),    # progress frame
            ((0x2533, 149, 159), (0x3565, 7, 215), None),       # animate > 0
        ]
        refs = references(build.SPEC.read_bytes())
        for index, (cpu, ref) in enumerate(zip(model.CPUS, refs, strict=True)):
            data = model.embedded(self.kits, cpu)
            for change in variants:
                (pc, old, new), case = change[index], change[2]
                with self.subTest(cpu=cpu, pc=pc):
                    self.assertEqual(data[pc], old)
                    altered = seal(data[:pc] + bytes([new]) + data[pc+1:])
                    if case is None:
                        self.assertIn("edit", model.match(altered, ref))
                        continue
                    with self.assertRaisesRegex(Counterexample, "counterexample to " + case) as error:
                        model.match(altered, ref)
                    self.assertIn("arg10", error.exception.model)

    def test_changed_model(self):
        refs = references(build.SPEC.read_bytes())
        for cpu, ref in zip(model.CPUS, refs, strict=True):
            data = model.embedded(self.kits, cpu)
            record = model.match(data, ref)
            code = decode(ref, 7).functions
            ops = [(pc, op) for fn in code.values() for pc, op in fn.code.items()]
            literal = next(pc for pc, op in ops if op == ("lit", 0))
            loads = {len(op[1]): pc for pc, op in ops if op[0] == "table"}
            table = loads[13]
            # Change a valid literal, a PC-relative load, then a table value.
            edits = [(literal+3, 1), (table+16, 8)] if cpu == "x86_64" else [
                (literal, 32), (table+20, 64)]
            for pos, bit in [*edits, (record["tables_start"]+8, 1)]:
                altered = bytearray(data)
                altered[pos] ^= bit
                with self.subTest(cpu=cpu, pos=pos), self.assertRaisesRegex(ValueError, "different model"):
                    model.match(seal(bytes(altered)), ref)
            if cpu == "aarch64":
                # Shift the last table by one word past the end of the module.
                altered = bytearray(data)
                altered[loads[16]+20] ^= 64
                with self.assertRaisesRegex(ValueError, "invalid constant table extent"):
                    model.match(seal(bytes(altered)), ref)
            for pos, value in [(4, 0), (8, 79), (12, record["model_entry"]),
                               (12, record["tables_start"]), (16, 0), (24, 1)]:
                altered = bytearray(data)
                struct.pack_into("<I", altered, pos, value)
                with self.subTest(cpu=cpu, pos=pos), self.assertRaises(ValueError):
                    model.match(seal(bytes(altered)), ref)

    def test_changed_hosts(self):
        # Never run the altered hosts. Check missing and duplicate payloads.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "kits"
            shutil.copytree(self.kits, root)
            for cpu in model.CPUS:
                data = model.embedded(root, cpu)
                for os in model.SYSTEMS:
                    file = root / f"{cpu}-{os}" / ("Todo.exe" if os == "windows" else "bridge.o")
                    original = file.read_bytes()
                    for changed in (original.replace(data, b""), original + data):
                        file.write_bytes(changed)
                        with self.assertRaisesRegex(ValueError, "task mismatch"):
                            model.embedded(root, cpu)
                    file.write_bytes(original)

    def test_trace(self):
        events = list(trace())
        data = pack(events)
        expected = run([self.oracle], data)
        self.assertEqual(sha256(expected).hexdigest(),
                         "b04baf6fd1fc5df04a58d282b92bbd5650192f45841d6d6863db28c170539b7e")
        print(f"{len(events)} requests, {events.count(DRAW)} frames, {len(expected)} bytes, "
              f"sha256 {sha256(expected).hexdigest()}")
        for cpu, command in self.commands.items():
            actual = run(command, data)
            if actual != expected:
                i = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b),
                         min(len(actual), len(expected)))
                self.fail(f"{cpu} first mismatch at {i}: {actual[i:i+16]!r} vs {expected[i:i+16]!r}")

    def test_capacity(self):
        data = pack([INIT, (9, 6, 0, 0)]) + EVENT.pack(6, 0, 0, 0) * 65533 + pack([ROWS])
        # First remove the last row while the source is exactly one past
        # capacity, then shift a long suffix and finally the entire list.
        data += pack([(9, 131071, 0, 0), (9, 65535, 0, 0), (9, 1, 0, 0), ROWS])
        replies = 3 * (INFO.size + 12 * ROW.size)
        for command in self.commands.values():
            output = run(command, data)
            result = output[:-(replies + 65533 * ROW.size)]
            end = len(result) - 65536 * ROW.size
            last = end - INFO.size - 12 * ROW.size
            # Once at capacity, another activation must leave every field intact.
            self.assertEqual(result[last:end], result[2*last-end:last])
            self.assertEqual(INFO.unpack_from(result, last)[:6],
                             (65536, 1, 65536, 0, 65536*40-153, 131072))
            for i, row in enumerate(ROW.iter_unpack(result[end:])):
                self.assertEqual(row, (i, int(i == 0), 0))
            tail = output[len(result):]
            self.assertEqual(INFO.unpack_from(tail, replies - INFO.size - 12 * ROW.size)[:3],
                             (65533, 0, 65536))
            for i, row in enumerate(ROW.iter_unpack(tail[replies:])):
                self.assertEqual(row, (i + 1 + int(i >= 32766), 0, 0))

    def test_bad_event(self):
        for command in self.commands.values():
            for data in [b"", pack([DRAW]), pack([INIT])+b"a",
                         *(pack([INIT, ev]) for ev in [(0, 2, 0, 0), (6, 2, 0, 0),
                           (7, -1, 0, 0), (7, 0, 1000000, 0), (1, 0, 0, 2),
                           (5, -3000001, 0, 0), (12, 0, 0, 0)])]:
                bad = subprocess.run(command, input=data, capture_output=True, timeout=5)
                self.assertEqual((bad.returncode, bad.stdout), (64, b""))

    def test_snapshots(self):
        prior, current = self.work / "prior", self.kits / "x86_64-linux"
        link(prior, prior / "todo")
        replay.linux(current, current / "todo")
        for mode in ("default", "timed"):
            for folder in (prior, current):
                subprocess.run([folder / "todo", "--scene", mode, "--snap", folder / "scene.png"],
                               timeout=15, check=True)
            self.assertEqual((prior / "scene.png").read_bytes(), (current / "scene.png").read_bytes())

    def test_platforms(self):
        for cpu in stream.CPUS:
            kits = [self.kits / f"{cpu}-{system}" for system in ("linux", "macos", "windows")]
            linux, mac, win = kits
            modules = [(k / "module.ksm").read_bytes() for k in kits]
            self.assertEqual(len(set(modules)), 1)
            if cpu == "x86_64":
                self.assertEqual(replay.replay(linux)["scene"], "passed")
            self.check_macos(mac, cpu, modules[0])
            exe = win / "Todo.exe"
            replay.verify(win, exe)
            image = exe.read_bytes()
            command = '"Rune Todo.exe" /test'
            self.assertEqual(windows(cpu, image, command), 0)
            changed = bytearray(image)
            changed[image.index(modules[0])+32] ^= 1
            self.assertEqual(windows(cpu, changed, command), 65)
            if cpu == "aarch64":
                self.assertEqual(windows(cpu, image, command, arm_crc=True), 0)
                self.assertEqual(windows(cpu, changed, command, arm_crc=True), 65)

    def check_macos(self, kit, cpu, module):
        # Exercise the Mach-O bridge on multiple entries with one arena.
        obj = (kit / "bridge.o").read_bytes()
        self.assertEqual(obj[104:110], b"__text")
        start, = struct.unpack_from("<I", obj, 152)
        code = obj[start:obj.index(module, start)+len(module)]
        _, _, size, _, _, _ = stream.HEADER.unpack_from(module)
        vm, reg, pc, sp, result, saved = abi.caller(cpu, "macos", ())
        page = abi.PAGE
        arena = 5 << 32
        vm.mem_map(arena, (size+page-1)//page*page, abi.RW)
        vm.mem_map(abi.INPUT, page, uc.UC_PROT_READ)
        vm.mem_map(abi.CODE-page, (1+(len(code)+page-1)//page)*page, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        vm.mem_write(abi.CODE, code)
        before = [vm.reg_read(reg(r)) for r in saved]
        events = [INIT, (1,44,98,1), (3,44,98,1), (7,100000,0,0), DRAW]
        expected = run([self.oracle], pack(events))
        output = bytearray()
        for ev in events:
            vm.mem_write(abi.INPUT, EVENT.pack(*ev))
            vm.mem_write(arena+32, struct.pack("<6Q", abi.INPUT, 16, 0, abi.OUTPUT, page, 0))
            if cpu == "aarch64":
                vm.reg_write(reg("LR"), abi.RETURN)
                vm.reg_write(reg("X0"), arena)
            else:
                vm.reg_write(reg(sp), abi.TOP-8)
                vm.reg_write(reg("RDI"), arena)
            vm.emu_start(abi.CODE, abi.RETURN, timeout=5_000_000)
            self.assertEqual(vm.reg_read(reg(pc)), abi.RETURN)
            self.assertEqual(vm.reg_read(reg(result)), 0)
            self.assertEqual(vm.reg_read(reg(sp)), abi.TOP)
            self.assertEqual([vm.reg_read(reg(r)) for r in saved], before)
            n, = struct.unpack("<Q", vm.mem_read(arena+72, 8))
            output.extend(vm.mem_read(abi.OUTPUT, n))
        self.assertEqual(bytes(output), expected)


if __name__ == "__main__":
    unittest.main()
