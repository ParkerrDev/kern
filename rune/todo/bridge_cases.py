"""Cross-check the delivered stream bridges, including their real callback pointers."""
import json
import struct

import unicorn as uc

from native.stream import build, link
from tests import desktop_abi as abi
from tools import stream_replay, todo_task_replay
from tools.program_replay import Counterexample
from tools.stream_decode import Bridge

ARENA = 5 << 32
MASK = (1 << 64)-1
RX = uc.UC_PROT_READ | uc.UC_PROT_EXEC


def machine(cpu, system, host, size):
    vm, reg, pc, sp, _, _ = abi.caller(cpu, system, ())

    def pages(n):
        return (n+abi.PAGE-1)//abi.PAGE*abi.PAGE

    vm.mem_map(abi.CODE-abi.PAGE, abi.PAGE+pages(len(host)), RX)
    vm.mem_write(abi.CODE, host)
    vm.mem_map(ARENA, pages(size), abi.RW)
    vm.mem_map(abi.INPUT, abi.PAGE, abi.RW)
    vm.reg_write(reg("X26" if cpu == "aarch64" else "R15"), ARENA)
    return vm, reg, reg(pc), reg(sp)


def session(test, cpu, system, host, task, sites, data, capacity, status, expected, consumed):
    # Begin at the checksum comparison with the host's saved frame. This
    # exercises the real bridge, including fault recovery from nested calls.
    arm = cpu == "aarch64"
    size, = struct.unpack_from("<I", task, 8)
    vm, reg, pc, sp = machine(cpu, system, host, size)
    top = abi.TOP
    crc = int.from_bytes(task[-4:], "little")
    if arm:
        frame = top-176
        vm.mem_write(top-8, struct.pack("<Q", abi.RETURN))
        vm.reg_write(reg("W1"), crc)
    else:
        frame = top-80-(160 if system == "windows" else 0)
        vm.mem_write(frame, struct.pack("<I", 0x1f80))
        vm.reg_write(reg("RDI"), abi.CODE+sites["payload"]+len(task)-4)
    vm.reg_write(sp, frame)
    vm.reg_write(reg("W0" if arm else "EAX"), crc ^ int(status == 65))
    vm.mem_write(ARENA+32, struct.pack("<6Q", abi.INPUT, len(data), 0, abi.OUTPUT, capacity, 0))
    vm.mem_write(abi.INPUT, data)
    vm.mem_write(abi.OUTPUT, b"\xa5"*256)
    entered = []

    def capture(vm, address, length, extra):
        entered.append(struct.unpack("<4Q", vm.mem_read(ARENA, 32)))

    entry = abi.CODE+sites["entry"]
    vm.hook_add(uc.UC_HOOK_CODE, capture, begin=entry, end=entry)
    vm.emu_start(abi.CODE+sites["setup"], abi.RETURN, count=250000)
    slots = (frame, *(abi.CODE+sites[name] for name in ("fault", "read", "write")))
    test.assertEqual(entered, [] if status == 65 else [slots])
    test.assertEqual(vm.reg_read(pc), abi.RETURN)
    test.assertEqual(vm.reg_read(sp), top)
    test.assertEqual(vm.reg_read(reg("X0" if arm else "RAX")), status)
    test.assertEqual(vm.mem_read(ARENA, 32), bytes(32))
    test.assertEqual(struct.unpack("<6Q", vm.mem_read(ARENA+32, 48)),
                     (abi.INPUT, len(data), consumed, abi.OUTPUT, capacity, len(expected)))
    test.assertEqual(vm.mem_read(abi.OUTPUT, 256), expected.ljust(256, b"\xa5"))


def transfer_cases(fd):
    # Each tuple describes fd, task capacity, offset, count, stream capacity,
    # cursor and the expected signed return. Buffers are deliberately unaligned.
    for n in (0, 1, 2, 7, 15, 16, 17, 31, 32, 33, 47, 48, 49, 63):
        yield fd, 3+n, 3, n, n+5, 5, n
    for left in (0, 1, 15, 16, 17):
        yield fd, 91, 7, 64, 9+left, 9, -28 if fd else left
    yield 1-fd, 16, 0, 16, 32, 1, -9
    yield 1-fd, 16, 1, 16, 32, 1, -22
    yield fd, 1 << 63, 0, 1, 1, 0, -22
    yield fd, 16, MASK, 0, 32, 1, -22
    yield fd, 16, 0, MASK, 32, 1, -22
    yield fd, 16, 0, 1, 1 << 63, 0, -22
    yield fd, 16, 0, 1, 32, 33, -22
    yield fd, 16, 0, 1, 32, MASK, -22


def callback(test, cpu, system, host, sites, direction):
    vm, reg, pc, _ = machine(cpu, system, host, abi.PAGE)
    arm = cpu == "aarch64"
    args = ("X0", "X1", "X2", "X3", "X4") if arm else ("RDI", "RSI", "RDX", "RCX", "R8")
    entry = abi.CODE+sites["write" if direction else "read"]
    base = abi.OUTPUT if direction else abi.INPUT
    slot = 56 if direction else 32
    touched = []

    def observe(vm, access, address, size, value, context):
        touched.append((access, address, size))

    for start, end in ((ARENA+80, ARENA+abi.PAGE-1), (base, base+abi.PAGE-1)):
        vm.hook_add(uc.UC_HOOK_MEM_READ | uc.UC_HOOK_MEM_WRITE, observe, begin=start, end=end)
    for i, (fd, cap, off, n, size, cursor, result) in enumerate(transfer_cases(direction)):
        with test.subTest(cpu=cpu, system=system, channel=direction, case=i):
            arena = bytearray(range(256))
            stream = bytearray(reversed(range(256)))
            struct.pack_into("<3Q", arena, slot, base+1, size, cursor)
            vm.mem_write(ARENA, bytes(arena))
            vm.mem_write(base, bytes(stream))
            if arm:
                vm.reg_write(reg("LR"), abi.RETURN)
            else:
                vm.reg_write(reg("RSP"), abi.TOP-8)
            for name, value in zip(args, (fd, ARENA+83, cap, off, n), strict=True):
                vm.reg_write(reg(name), value)
            touched.clear()
            vm.emu_start(entry, abi.RETURN, count=2000)
            # Compare every byte touched, even a write of its old value.
            written = {b for access, p, k in touched if access == uc.UC_MEM_WRITE for b in range(p, p+k)}
            loaded = {b for access, p, k in touched if access == uc.UC_MEM_READ for b in range(p, p+k)}
            src, dst = ARENA+83+off, base+1+cursor
            if not direction:
                src, dst = dst, src
            test.assertEqual(loaded, set(range(src, src+max(result, 0))))
            test.assertEqual(written, set(range(dst, dst+max(result, 0))))
            test.assertEqual(vm.reg_read(pc), abi.RETURN)
            test.assertEqual(vm.reg_read(reg("X0" if arm else "RAX")), result & MASK)
            if result >= 0:
                a, b = 83+off, 1+cursor
                if direction:
                    stream[b:b+result] = arena[a:a+result]
                else:
                    arena[a:a+result] = stream[b:b+result]
                struct.pack_into("<Q", arena, slot+16, cursor+result)
            test.assertEqual(vm.mem_read(ARENA, 256), arena)
            test.assertEqual(vm.mem_read(base, 256), stream)


class BridgeCases:
    def bridges(self):
        for record in json.loads(todo_task_replay.REPORT.read_bytes())["models"]:
            cpu = record["cpu"]
            task, hosts = todo_task_replay.images(self.kits, cpu)
            for sites in record["bridge"]["hosts"]:
                system = sites["system"]
                yield cpu, system, hosts[system], task, sites

    def test_bridge_session(self):
        init = bytes(16)
        dump = struct.pack("<4i", 11, 0, 0, 0)
        status = struct.pack("<14i", 3, 1, 3, 0, 0, -1, -1, 0, 104000, 0, 0, -1, 0, 0)
        rows = b"".join(struct.pack("<IIq", i, int(i == 0), 0) for i in range(3))
        reply = status+rows
        cases = ((init+dump, 152, 0, reply+rows, 32), (init, 104, 0, reply, 16),
                 (init+dump[:15], 152, 64, reply, 31), (dump+init, 152, 64, b"", 16),
                 (init, 55, 2, b"", 16), (init, 103, 2, status, 16), (init, MASK, 2, b"", 16),
                 (init, 104, 65, b"", 0))
        for image in self.bridges():
            for case in cases:
                with self.subTest(cpu=image[0], system=image[1], case=case[:3]):
                    session(self, *image, *case)

    def test_bridge_callbacks(self):
        for cpu, system, host, _, sites in self.bridges():
            for direction in (0, 1):
                callback(self, cpu, system, host, sites, direction)

    def test_portable_bridge(self):
        # A second program uses the command-line bridge with portable CRC.
        src = self.work/"copy.kn"
        src.write_text("task { buf b[33]; proc main() { let n=read(0,b,0,33); write(1,b,0,n); return 0; } }")
        for cpu in build.CPUS:
            hosts = {}
            for system in todo_task_replay.SYSTEMS:
                work = self.work/("copy-"+cpu+"-"+system)
                work.mkdir()
                task, storage, entry = build.module(work, src, cpu)
                obj = build.assemble(work, cpu, system, storage, entry, len(task))
                file = obj
                if system == "windows":
                    file = work/"copy.exe"
                    link.build(work, cpu, system, obj, file, storage, 64, 64)
                hosts[system] = file.read_bytes()
            checks = stream_replay.verify(task, hosts)
            self.assertEqual((len(checks["hosts"]), len(checks["queries"])), (3, 18))

    def test_bridge_layout(self):
        # The three callback addresses, module call and recovery stack.
        setup = ((15, 26, 37, 46, 63), (16, 24, 28, 40, 56))
        # Both channel offsets, guard target, cursor load, direction, copy
        # itself, cursor store and (on ARM) both back edges and scalar store.
        body = ((6, 18, 23, 53, 99, 111, 118),
                (5, 17, 21, 65, 112, 144, 181, 152, 164, 172))
        for cpu, system, host, task, sites in self.bridges():
            arm = cpu == "aarch64"
            for start, offsets in (("setup", setup[arm]), ("read", body[arm])):
                for offset in offsets:
                    with self.subTest(cpu=cpu, system=system, start=start, offset=offset):
                        changed = bytearray(host)
                        changed[sites[start]+offset] ^= 1
                        with self.assertRaises(ValueError):
                            Bridge(bytes(changed), cpu).parse(task, cpu, system)

    def test_bridge_semantics(self):
        changes = (
            ((0x0b, 1, 0), (0x0c, 0x29, 9)),              # wrong descriptor
            ((0x28, 0x77, 0x73), (0x2c, 8, 2)),           # reject exact fit
            ((0x2d, 0x75, 0x74), (0x34, 0x41, 0x40)),     # reverse fd test
            ((0x58, 0x75, 0x74), (0x5f, 0xb5, 0xb4)),     # swap read and write
            ((0x5f, 0x47, 0x42), (0x65, 0x90, 0x80)),     # select the larger extent
            ((0x69, 0x77, 0x73), (0x7c, 0x48, 0x42)),     # reject exact output
            ((0x7e, 0xf7, 0xf6), (0xbc, 0, 32)),          # wrong fd error
            ((0x86, 0xe4, 0xe5), (0xc4, 0x60, 0x40)),     # wrong capacity error
            ((0x8e, 0xea, 0xeb), (0xcc, 0xa0, 0x80)),     # wrong slice error
        )
        for cpu, system, host, task, sites in self.bridges():
            if system != "linux":
                continue
            for pair in changes:
                offset, old, new = pair[cpu == "aarch64"]
                with self.subTest(cpu=cpu, offset=offset):
                    pc = sites["read"]+offset
                    self.assertEqual(host[pc], old)
                    bad = host[:pc]+bytes([new])+host[pc+1:]
                    with self.assertRaises(Counterexample):
                        stream_replay.verify(task, {system: bad})

    def test_equivalent_copy_length(self):
        # Selecting either operand on equality must still implement minimum.
        for cpu, system, host, task, sites in self.bridges():
            if system != "linux":
                continue
            pc = sites["read"]+(0x5f if cpu == "x86_64" else 0x65)
            value = 0x43 if cpu == "x86_64" else 0x30
            changed = host[:pc]+bytes([value])+host[pc+1:]
            checks = stream_replay.verify(task, {system: changed})
            self.assertNotEqual(checks["hosts"][0]["callbacks_sha256"], sites["callbacks_sha256"])
