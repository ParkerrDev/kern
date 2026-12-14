"""Reach the canvas limit through ordinary events and compare with the old host."""
import struct
import subprocess

from rune.todo.checksum_cases import ARENA, Startup, machine
from rune.todo.stream_cases import event
from tests import desktop_abi as abi
from tests.program_replay import seal
from tools import todo_task_replay as replay
from tools.program_replay import Counterexample


def crowded():
    # Keep the first completed row. Removing the next sixteen in the same
    # tick fills the exit ring. Tab focuses a checkbox and scroll exposes
    # part of the fifth live row above the footer.
    add = b"".join(event(9, 2*i, 0, 0) for i in range(3, 22))
    remove = event(9, 3, 0, 1)*16
    focus = event(6, 1, 0, 0)
    return event(0, 1, 0, 0)+add+remove+focus+event(5, -3000000, 0, 0)+event(5, 39, 0, 0)


def reference(exe, data):
    return subprocess.run([exe], input=data, capture_output=True, check=True, timeout=20).stdout


class CanvasCases:
    def test_canvas_limit(self):
        prefix, draw = crowded(), event(10, 0, 0, 0)
        replies = reference(self.oracle, prefix)
        control = reference(self.oracle, prefix+draw)
        self.assertTrue(control.startswith(replies))
        canvas = control[len(replies):]
        self.assertEqual(len(canvas), 5584)
        self.assertEqual(struct.unpack_from("<I", canvas), (93,))
        for image, fast in self.paths():
            with self.subTest(cpu=image[0], system=image[1], fast=fast):
                runner = Startup(self, image, fast)
                vm = runner.vm
                room = abi.PAGE*4
                vm.mem_map(abi.OUTPUT+abi.PAGE, room-abi.PAGE, abi.RW)
                runner.run(prefix, len(replies), 0, replies, len(prefix), room=room)
                before = bytes(vm.mem_read(ARENA+152, 0x100298-152))
                globals_before = bytes(vm.mem_read(ARENA+0x1020a0, 22*8))
                for available in (5583, 5584, 7684):
                    # Poison every canvas byte, including padding, and the old item count.
                    vm.mem_write(ARENA+0x100298, b"\xa5"*7684)
                    vm.mem_write(ARENA+0x102150, b"\xff"*8)
                    fail = available < len(canvas)
                    runner.run(draw, available, 2 if fail else 0, b"" if fail else canvas, 16, room=room)
                    self.assertEqual(vm.mem_read(ARENA+0x100298, 7684), canvas.ljust(7684, b"\xa5"))
                    self.assertEqual(vm.mem_read(ARENA+152, len(before)), before)
                    self.assertEqual(vm.mem_read(ARENA+0x1020a0, len(globals_before)), globals_before)

    def test_canvas_text(self):
        titles = (b"Write the view", b"Run it headless", b"Ship it", b"Todo ", b"Remove", b"Add a todo", b"Timed curves")
        numbers = [4, 4294967295, *(10**k+d for k in range(1, 10) for d in (-1, 0, 1))]
        cases = [(i, 0, title) for i, title in enumerate(titles)]
        cases.extend((3, n, b"Todo "+str(n).encode()) for n in numbers)
        for record, image, _ in self.images():
            cpu = record["cpu"]
            size, = struct.unpack_from("<I", image, 8)
            vm, reg, pc, _, _ = machine(cpu, "linux", image, size)
            vm.reg_write(reg("X26" if cpu == "aarch64" else "R15"), ARENA)
            if cpu == "aarch64":
                vm.reg_write(reg("X28"), abi.TOP)
            saved = vm.context_save()
            label = abi.CODE+record["canvas"]["helpers"]["label"]
            for title, number, text in cases:
                with self.subTest(cpu=cpu, title=title, number=number):
                    vm.context_restore(saved)
                    args = (1, -1, -2147483648, 202, 0xeff0f2, title, number)
                    vm.mem_write(abi.TOP, struct.pack("<7q", *reversed(args)))
                    vm.mem_write(ARENA+0x100298, b"\xa5"*7684)
                    vm.mem_write(ARENA+0x102150, struct.pack("<Q", 127))
                    vm.emu_start(label, abi.RETURN, count=10000)
                    self.assertEqual(vm.reg_read(pc), abi.RETURN)
                    self.assertEqual(vm.reg_read(reg("X0" if cpu == "aarch64" else "RAX")), 0)
                    final = struct.pack("<7i32s", *args[:4], 16, 0, args[4], text)
                    self.assertEqual(vm.mem_read(ARENA+0x100298, 7684), final.rjust(7684, b"\xa5"))
                    self.assertEqual(vm.mem_read(ARENA+0x102150, 8), struct.pack("<Q", 128))

    def test_canvas_altered(self):
        # Recompute the CRC after editing a single literal. These all decode.
        # A one-byte shift in the first item overflows the last record.
        changes = [(0x360e, 0x50e0, "safety"), (0x3e95, 0x5e50, "records"),
                   (0x47df, 0x6ad0, "geometry"), (0x4cab, 0x7158, "output")]
        for record, image, ref in self.images():
            arm = record["cpu"] == "aarch64"
            for x86, a64, case in changes:
                with self.subTest(cpu=record["cpu"], case=case):
                    broken = bytearray(image)
                    broken[a64 if arm else x86+3] ^= 32 if arm else 1
                    data = seal(bytes(broken))
                    layout, model = replay.match_model(data, ref)
                    with self.assertRaisesRegex(Counterexample, "counterexample to "+case):
                        replay.verify_canvas(data, model, layout)

    def test_canvas_structure(self):
        # Cover caption data, saved loop registers, decimal digits, channel
        # masks, the clip height and the callback address.
        changes = [(0x396e, 0x5688), (0x3aa6, 0x583c), (0x3bf2, 0x59e0), (0x4271, 0x63f4),
                   (0x443e, 0x6654), (0x4ce2, 0x71b8)]
        for record, image, ref in self.images():
            start = record["canvas"]["text_start"]
            positions = [pair[record["cpu"] == "aarch64"] for pair in changes]
            for pc in (*positions, start, start+8*76):
                with self.subTest(cpu=record["cpu"], pc=pc):
                    broken = bytearray(image)
                    broken[pc] ^= 1
                    data = seal(bytes(broken))
                    layout, model = replay.match_model(data, ref)
                    with self.assertRaises(ValueError) as exc:
                        replay.verify_canvas(data, model, layout)
                    self.assertNotIsInstance(exc.exception, Counterexample)

    def test_canvas_animation(self):
        prefix = crowded()
        change = event(7, 16667, 0, 0)+event(10, 0, 0, 0)
        replies = reference(self.oracle, prefix)
        expected = reference(self.oracle, prefix+change*15)
        self.assertTrue(expected.startswith(replies))
        frames = []
        at = len(replies)
        for _ in range(15):
            # Six remaining rows give a 56 + 6*16 byte update response.
            count, = struct.unpack_from("<i", expected, at+152)
            end = at+152+4+60*count
            frames.append(expected[at:end])
            at = end
        self.assertEqual(at, len(expected))
        self.assertGreater(len(frames[0]), len(frames[-1]))
        for image, fast in self.paths():
            runner = Startup(self, image, fast)
            room = abi.PAGE*4
            runner.vm.mem_map(abi.OUTPUT+abi.PAGE, room-abi.PAGE, abi.RW)
            runner.run(prefix, len(replies), 0, replies, len(prefix), room=room)
            for index, response in enumerate(frames):
                with self.subTest(cpu=image[0], system=image[1], fast=fast, step=index+1):
                    runner.run(change, len(response), 0, response, len(change), room=room)

    def test_canvas_equivalent(self):
        # Clamping at 312 and clamping strictly above it give the same width.
        for record, image, ref in self.images():
            if record["cpu"] == "x86_64":
                pc, old, new, reversed_test = 0x4880, 0x8e, 0x8c, 0x8d
            else:
                pc, old, new, reversed_test = 0x6b99, 0xd7, 0xb7, 0xa7
            self.assertEqual(image[pc], old)
            changed = bytearray(image)
            changed[pc] = new
            data = seal(bytes(changed))
            layout, model = replay.match_model(data, ref)
            proof = replay.verify_canvas(data, model, layout)
            self.assertNotEqual(proof["queries"], record["canvas"]["queries"])
            changed[pc] = reversed_test
            data = seal(bytes(changed))
            layout, model = replay.match_model(data, ref)
            with self.assertRaisesRegex(Counterexample, "counterexample to geometry"):
                replay.verify_canvas(data, model, layout)
