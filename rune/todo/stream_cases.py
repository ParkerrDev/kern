"""Exercise Todo through the actual KSM1 entry and observe both stream callbacks."""
import json
import struct

import unicorn as uc

from rune.todo.app import build
from tests import desktop_abi as abi
from tests.program_replay import seal
from tools import todo_task_replay as model
from tools.program_replay import Counterexample
from tools.todo_replay import references


def event(*args):
    return struct.pack("<4i", *args)


def snapshot(image, count):
    size, = struct.unpack_from("<I", image, 8)
    data = bytearray(size)
    data[80:152] = b"\xa5"*72
    rows = b"".join(struct.pack("<IIq", i, i % 2, 0) for i in range(count))
    data[152:152+len(rows)] = rows
    struct.pack_into("<22q", data, 0x1020a0, count, count//2, 0xfffffffe, 0, 0, -1, 1,
                     -1, -1, 0, -300, -7, 0, 0, 15, -1, 0, 0, 15, 27, 0, 0)
    return data, rows


def emulate(test, image, cpu, initial, data, fail_at=None):
    """Trace actual fd, buffer, capacity, offset, length, bytes and return code."""
    vm, reg, pc, _, _, _ = abi.caller(cpu, "linux", ())
    arm = cpu == "aarch64"
    page, arena = abi.PAGE, 5 << 32
    fault, read, write = abi.CODE-64, abi.CODE-48, abi.CODE-32
    vm.mem_map(arena, (len(initial)+page-1)//page*page, abi.RW)
    vm.mem_map(abi.CODE-page, (1+(len(image)+page-1)//page)*page, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    vm.mem_write(abi.CODE, image)
    vm.mem_write(arena, bytes(initial))
    vm.mem_write(arena+8, struct.pack("<3Q", fault, read, write))
    vm.reg_write(reg("X26" if arm else "R15"), arena)
    if arm:
        vm.reg_write(reg("X28"), abi.TOP)
    registers = ("X0", "X1", "X2", "X3", "X4") if arm else ("RDI", "RSI", "RDX", "RCX", "R8")
    status = reg("X0" if arm else "RAX")
    trace, cursor = [], 0

    def callback(machine, address, size, context):
        nonlocal cursor
        if address == fault:
            machine.emu_stop()
            return
        fd, base, cap, offset, count = [machine.reg_read(reg(name)) for name in registers]
        test.assertEqual(offset, 0)
        test.assertIn(address, (read, write))
        test.assertLessEqual(count, cap)
        test.assertLessEqual(base+cap, arena+len(initial))
        test.assertGreaterEqual(base, arena+80)
        if address == read:
            test.assertEqual((fd, base-arena, cap, count), (0, 80, 16, 16))
            part = data[cursor:cursor+count]
            if fail_at != len(trace):
                machine.mem_write(base, part)
                cursor += len(part)
        else:
            test.assertEqual(fd, 1)
            test.assertIn((base-arena, cap), ((96, 56), (152, 1048576)))
            part = bytes(machine.mem_read(base, count))
        machine.reg_write(status, -1 if fail_at == len(trace) else len(part))
        trace.append((fd, part))

    for target in (fault, read, write):
        vm.mem_write(target, bytes.fromhex("c0035fd6" if arm else "c3"))
    vm.hook_add(uc.UC_HOOK_CODE, callback, begin=fault, end=write)
    entry, = struct.unpack_from("<I", image, 12)
    vm.emu_start(abi.CODE+entry, abi.RETURN, count=250000)
    test.assertEqual(vm.reg_read(reg(pc)), abi.RETURN if fail_at is None else fault)
    return vm.reg_read(status), trace, vm.mem_read(arena+80, len(initial)-80)


def recheck(record, image, reference, part):
    _, program = model.match_model(image, reference)
    if part == "reply":
        return model.verify_reply(image, program, record["clock"])
    if part == "dispatch":
        return model.verify_dispatch(image, program, record["update"], record["reply"], record["canvas"])
    return model.verify_stream(image, program, record["dispatch"])


class StreamCases:
    def images(self):
        records = json.loads(model.REPORT.read_bytes())["models"]
        for record, ref in zip(records, references(build.SPEC.read_bytes()), strict=True):
            yield record, model.embedded(self.kits, record["cpu"]), ref

    def test_stream_bytes(self):
        hit = event(8, -(1 << 31), (1 << 31)-1, 1)
        clock = event(7, 0, 999999, 0)
        dump = event(11, -1, 0, 0)
        for record, image, _ in self.images():
            cpu = record["cpu"]
            for count in (0, 1, 12, 13, 65536):
                with self.subTest(cpu=cpu, count=count):
                    data, rows = snapshot(image, count)
                    result, trace, actual = emulate(self, image, cpu, data, hit+clock+dump)
                    expected = []
                    for request, fraction in ((hit, 0), (clock, 999999)):
                        info = struct.pack("<iiI11i", count, count//2, 0xfffffffe, 0, 0, -1, -1,
                                           0, -300, -7, 1, -1, fraction, 1)
                        expected.extend([(0, request), (1, info)])
                        if count:
                            expected.append((1, rows[:192]))
                    expected.append((0, dump))
                    if count:
                        expected.append((1, rows))
                    expected.append((0, b""))
                    self.assertEqual(result, 0)
                    self.assertEqual(trace, expected)
                    data[80:152] = dump+info
                    self.assertEqual(actual, data[80:])

    def test_stream_stop(self):
        dump = event(11, 0, 0, 0)
        bad = (event(-1, 0, 0, 0), event(0, 2, 0, 0), event(5, 3000001, 0, 0),
               event(6, -2, 0, 1), event(7, 1000000, 1000000, 1), event(10, 0, 0, -1))
        for record, image, _ in self.images():
            cpu = record["cpu"]
            initial, rows = snapshot(image, 1)
            for prefix in (b"", dump):
                for tail in [dump[:i] for i in range(0 if not prefix else 1, 16)] + list(bad):
                    with self.subTest(cpu=cpu, prefix=bool(prefix), tail=tail):
                        data = prefix+tail+(dump if len(tail) == 16 else b"")
                        result, trace, actual = emulate(self, image, cpu, initial, data)
                        before = [(0, dump), (1, rows)] if prefix else []
                        self.assertEqual((result, trace), (64, before+[(0, tail)]))
                        expected = initial[80:]
                        expected[:len(prefix)] = prefix
                        expected[:len(tail)] = tail
                        self.assertEqual(actual, expected)

    def test_callback_fault(self):
        data = event(8, -1, -1, 1) + event(11, 0, 0, 0)
        for record, image, _ in self.images():
            initial, _ = snapshot(image, 1)
            for index in range(6):
                with self.subTest(cpu=record["cpu"], callback=index):
                    _, trace, _ = emulate(self, image, record["cpu"], initial, data, index)
                    self.assertEqual(len(trace), index+1)

    def test_stream_structure(self):
        # Store width, callback pop order, sign check, update and reply calls,
        # read destination, signed load, stack cleanup and loop target.
        sites = {"reply": ((0x5118, 0x53de, 0x53eb), (0x786c, 0x7c10, 0x7c2c)),
                 "dispatch": ((0x5804, 0x5833), (0x8390, 0x83ec)),
                 "stream": ((0x584f, 0x58fa, 0x5984, 0x59f1), (0x8415, 0x8544, 0x85e0, 0x8698))}
        for record, image, ref in self.images():
            for part, pair in sites.items():
                for pc in pair[record["cpu"] == "aarch64"]:
                    with self.subTest(cpu=record["cpu"], pc=pc):
                        data = bytearray(image)
                        data[pc] ^= 1
                        with self.assertRaises(ValueError) as error:
                            recheck(record, seal(bytes(data)), ref, part)
                        self.assertNotIsInstance(error.exception, Counterexample)

    def test_stream_meaning(self):
        changes = (
            ((0x50e8, 160, 168), (0x7835, 20, 21), "reply", "header"),    # completed for count
            ((0x53d9, 56, 48), (0x7c09, 7, 6), "reply", "output"),         # missing last two words
            ((0x5418, 12, 13), (0x7c80, 128, 160), "reply", "output"),     # thirteenth sample
            ((0x5463, 16, 8), (0x7cfd, 2, 1), "reply", "output"),          # half a row
            ((0x54ba, 11, 12), (0x7da4, 96, 128), "dispatch", "routing"),   # unknown op
            ((0x54f2, 1, 2), (0x7e04, 32, 64), "dispatch", "routing"),      # animation bit
            ((0x5573, 0, 1), (0x7eec, 0, 32), "dispatch", "safety"),       # fresh allocation
            ((0x55c7, 192, 193), (0x7f98, 0, 32), "dispatch", "routing"),   # wheel limit
            ((0x56be, 157, 159), (0x8161, 183, 215), "dispatch", "routing"),  # carry limit
            ((0x5748, 16, 8), (0x8265, 2, 1), "dispatch", "effects"),       # partial dump
            ((0x577a, 0, 1), (0x82c4, 0, 32), "dispatch", "effects"),       # stale fraction
            ((0x581f, 0, 1), (0x83b4, 0, 32), "dispatch", "routing"),       # suppress error
            ((0x589f, 64, 0), (0x849d, 8, 0), "stream", "framing"),        # accept empty
            ((0x58c1, 16, 8), (0x84ed, 2, 1), "stream", "safety"),          # read stale words
            ((0x5920, 84, 80), (0x8564, 130, 2), "stream", "framing"),      # duplicate op
            ((0x5998, 0, 1), (0x8600, 0, 32), "stream", "framing"),        # next read on failure
        )
        for record, image, ref in self.images():
            for x86, arm, part, case in changes:
                pc, old, new = arm if record["cpu"] == "aarch64" else x86
                with self.subTest(cpu=record["cpu"], pc=pc):
                    self.assertEqual(image[pc], old)
                    data = seal(image[:pc]+bytes([new])+image[pc+1:])
                    with self.assertRaisesRegex(Counterexample, "counterexample to "+case) as error:
                        recheck(record, data, ref, part)
                    if part == "dispatch" and case == "safety":
                        # Changing the initialization guard lets a row dump
                        # read an arbitrary old count before the first reset.
                        witness = error.exception.model
                        self.assertEqual((witness["arg0"], witness["arg5"]), (11, 0))
                        self.assertGreater(witness["arg4"], 65536)

    def test_equivalent_sample(self):
        # Limiting the sample at count > 12 is equivalent to count >= 13.
        pairs = (((0x540b, 12, 13), (0x5410, 142, 140)), ((0x7c60, 128, 160), (0x7c71, 215, 183)))
        for (record, image, ref), changes in zip(self.images(), pairs, strict=True):
            data = bytearray(image)
            for pc, old, new in changes:
                self.assertEqual(data[pc], old)
                data[pc] = new
            report = recheck(record, seal(bytes(data)), ref, "reply")
            self.assertNotEqual(report["queries"], record["reply"]["queries"])
