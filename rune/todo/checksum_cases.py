"""Exercise the native feature probes, complete module reads and early rejection."""
import struct

import unicorn as uc
from unicorn import x86_const

from native.stream import build
from tests import desktop_abi as abi
from tests.program_replay import seal
from tools.stream_decode import Bridge

ARENA = 5 << 32
MASK = (1 << 64)-1
RX = uc.UC_PROT_READ | uc.UC_PROT_EXEC


def machine(cpu, system, host, size):
    vm, reg, pc, sp, _, saved = abi.caller(cpu, system, ())

    def pages(n):
        return (n+abi.PAGE-1)//abi.PAGE*abi.PAGE

    vm.mem_map(abi.CODE-abi.PAGE, abi.PAGE+pages(len(host)), RX)
    vm.mem_write(abi.CODE, host)
    vm.mem_map(ARENA, pages(size), abi.RW)
    vm.mem_map(abi.INPUT, abi.PAGE, abi.RW)
    return vm, reg, reg(pc), reg(sp), saved


def install_probe(test, vm, reg, crc, fast):
    calls = []
    if crc["probe"] is None:
        test.assertEqual(fast, crc["selection"] == "required")
        return calls

    site = abi.CODE+crc["probe"]
    if crc["selection"] == "cpuid":
        def cpuid(vm, extra):
            calls.append(vm.reg_read(reg("RIP")))
            test.assertEqual(vm.reg_read(reg("EAX")), 1)
            vm.reg_write(reg("EBX"), 0x12345678)
            vm.reg_write(reg("ECX"), (1 << 20) if fast else (1 << 19))
            return True
        vm.hook_add(uc.UC_HOOK_INSN, cpuid, None, 1, 0, x86_const.UC_X86_INS_CPUID)
    else:
        # Model only the external call. Its argument, result test and the
        # rest of the code run in the original executable or object.
        def feature(vm, address, length, extra):
            calls.append(address)
            linux = crc["selection"] == "getauxval"
            test.assertEqual(vm.reg_read(reg("X0")), 16 if linux else 31)
            result = (128 if fast else 64) if linux else int(fast)
            vm.reg_write(reg("X0"), result)
            vm.reg_write(reg("LR"), address+length)
            vm.reg_write(reg("PC"), address+length)
        vm.hook_add(uc.UC_HOOK_CODE, feature, begin=site, end=site)
    return calls


class Startup:
    def __init__(self, test, image, fast):
        cpu, system, host, task, sites = image
        self.test, self.sites, self.fast = test, sites, fast
        self.size, = struct.unpack_from("<I", task, 8)
        vm, reg, self.pc, self.sp, saved = machine(cpu, system, host, self.size)
        self.vm, self.reg = vm, reg
        arm = cpu == "aarch64"
        arg = "X0" if arm else ("RCX" if system == "windows" else "RDI")
        vm.reg_write(reg(arg), ARENA)
        self.status = reg("X0" if arm else "RAX")
        self.frame = abi.TOP-(176 if arm else (240 if system == "windows" else 80))
        controls = {"FPCR": 0x3000000, "FPSR": 0x8000000} if arm else {"MXCSR": 0x1f80}
        for name, value in controls.items():
            vm.reg_write(reg(name), value)
        self.protected = {reg(name): vm.reg_read(reg(name)) for name in [*saved, *controls]}
        self.crc, self.task = sites["checksum"], task
        self.module = abi.CODE+sites["payload"]
        self.calls = install_probe(test, vm, reg, self.crc, fast)
        self.entered = []
        entry = abi.CODE+sites["entry"]
        vm.hook_add(uc.UC_HOOK_CODE, self.capture, begin=entry, end=entry)
        self.saved = vm.context_save()

    def capture(self, vm, address, length, extra):
        self.entered.append(struct.unpack("<4Q", vm.mem_read(ARENA, 32)))

    def trace_reads(self):
        reads = []

        def observe(vm, kind, address, size, value, extra):
            if not self.entered:
                reads.append((address-self.module, size))

        self.vm.hook_add(uc.UC_HOOK_MEM_READ, observe, begin=self.module, end=self.module+len(self.task)-1)
        return reads

    def check_reads(self, reads):
        count = len(self.task)-4
        width = 8 if self.fast else 1
        end = count-count%width
        expected = [(i, width) for i in range(0, end, width)]
        expected.extend((i, 1) for i in range(end, count))
        expected.append((count, 4))
        self.test.assertEqual(len(reads), len(expected))
        for actual, wanted in zip(reads, expected, strict=True):
            if actual != wanted:
                self.test.fail(f"checksum read {actual} instead of {wanted}")

    def run(self, data, capacity, status, expected, consumed, *, room=256):
        vm, test, sites = self.vm, self.test, self.sites
        vm.context_restore(self.saved)
        self.calls.clear()
        self.entered.clear()
        vm.mem_write(ARENA+32, struct.pack("<6Q", abi.INPUT, len(data), 0, abi.OUTPUT, capacity, 0))
        vm.mem_write(abi.INPUT, data)
        vm.mem_write(abi.OUTPUT, b"\xa5"*room)
        vm.emu_start(abi.CODE+self.crc["start"], abi.RETURN, count=5000000)
        slots = (self.frame, *(abi.CODE+sites[name] for name in ("fault", "read", "write")))
        test.assertEqual(self.entered, [] if status == 65 else [slots])
        test.assertEqual(self.calls, [] if self.crc["probe"] is None else [abi.CODE+self.crc["probe"]])
        test.assertEqual(vm.reg_read(self.pc), abi.RETURN)
        test.assertEqual(vm.reg_read(self.sp), abi.TOP)
        test.assertEqual(vm.reg_read(self.status), status)
        for register, value in self.protected.items():
            test.assertEqual(vm.reg_read(register), value)
        test.assertEqual(vm.mem_read(ARENA, 32), bytes(32))
        test.assertEqual(struct.unpack("<6Q", vm.mem_read(ARENA+32, 48)),
                         (abi.INPUT, len(data), consumed, abi.OUTPUT, capacity, len(expected)))
        test.assertEqual(vm.mem_read(abi.OUTPUT, room), expected.ljust(room, b"\xa5"))


def bursts(size):
    checksum = 8*(size-4)
    # Bit positions use the reflected, low-bit-first order of CRC-32C.
    return ((0, 1), (3, 0x7f), (257, 0xff), (checksum//2, 0x1ab01),
            (checksum-31, 0x40000001), (checksum-32, 0xffffffff),
            (checksum-13, 0x81040003), (checksum, 0xffffffff), (checksum+31, 1))


def instruction_sites(cpu, system, host, crc):
    yield crc["start"]
    word, byte, probe = (crc[key] for key in ("word", "byte", "probe"))
    if cpu == "x86_64":
        # Payload displacement and size, feature, loop bounds and branches.
        yield from (probe-16, probe-9, probe, probe+5, probe+7, word-1, word, word+14, word+15)
        yield from (byte+4, byte+11, byte+15, byte+21, byte+30, byte+32)
        return
    yield from (word-4, word, word+12, word+16)
    if probe is not None:
        yield from (probe, probe+4, probe+8, probe+12, probe+16, word-8)
        yield from (byte-8, byte+8, byte+12, byte+32, byte+40)
        yield host.index(crc["selection"].encode()+b"\0")
        if system == "windows":
            yield crc["target"]+4
    else:
        yield host.index(b"_kern_stream\0")
        yield from (word-24, word-20, word-16)


class ChecksumCases:
    def paths(self):
        arm = {"linux": "getauxval", "windows": "IsProcessorFeaturePresent", "macos": "required"}
        remaining = {(cpu, system) for cpu in build.CPUS for system in arm}
        for image in self.bridges():
            cpu, system, _, _, sites = image
            remaining.remove((cpu, system))
            crc = sites["checksum"]
            expected = arm[system] if cpu == "aarch64" else "cpuid"
            self.assertEqual(crc["selection"], expected)
            self.assertIsNotNone(crc["word"])
            self.assertEqual(crc["byte"] is None, expected == "required")
            yield image, True
            if expected != "required":
                yield image, False
        self.assertFalse(remaining)

    def test_bridge_session(self):
        init = bytes(16)
        dump = struct.pack("<4i", 11, 0, 0, 0)
        status = struct.pack("<14i", 3, 1, 3, 0, 0, -1, -1, 0, 104000, 0, 0, -1, 0, 0)
        rows = b"".join(struct.pack("<IIq", i, int(i == 0), 0) for i in range(3))
        reply = status+rows
        cases = ((init+dump, 152, 0, reply+rows, 32), (init, 104, 0, reply, 16),
                 (init+dump[:15], 152, 64, reply, 31), (dump+init, 152, 64, b"", 16),
                 (init, 55, 2, b"", 16), (init, 103, 2, status, 16), (init, MASK, 2, b"", 16))
        for image, fast in self.paths():
            for i, case in enumerate(cases):
                with self.subTest(cpu=image[0], system=image[1], fast=fast, case=i):
                    machine = Startup(self, image, fast)
                    if i == 0:
                        reads = machine.trace_reads()
                    machine.run(*case)
                    if i == 0:
                        machine.check_reads(reads)

    def test_crc_bursts(self):
        for image, fast in self.paths():
            runner = Startup(self, image, fast)
            valid = (bytes(15), 256, 64, b"", 15)
            accesses = []

            def touched(machine, kind, address, size, value, extra):
                if not runner.entered:
                    accesses.append(address)

            hooks = [runner.vm.hook_add(uc.UC_HOOK_MEM_READ | uc.UC_HOOK_MEM_WRITE, touched,
                                        begin=base, end=base+length-1)
                     for base, length in ((ARENA, runner.size), (abi.INPUT, abi.PAGE), (abi.OUTPUT, abi.PAGE))]
            runner.run(*valid)
            self.assertTrue(accesses)
            accesses.clear()
            for start, mask in bursts(len(runner.task)):
                with self.subTest(cpu=image[0], system=image[1], fast=fast, start=start, mask=mask):
                    offset, bit = divmod(start, 8)
                    length = (mask.bit_length()+bit+7)//8
                    data = runner.task[offset:offset+length]
                    changed = int.from_bytes(data, "little") ^ (mask << bit)
                    runner.vm.mem_write(runner.module+offset, changed.to_bytes(length, "little"))
                    try:
                        runner.run(bytes(15), 256, 65, b"", 0)
                        self.assertEqual(accesses, [])
                    finally:
                        runner.vm.mem_write(runner.module+offset, data)
            for hook in hooks:
                runner.vm.hook_del(hook)
            runner.run(*valid)

    def test_crc_instructions(self):
        for cpu, system, host, task, sites in self.bridges():
            for pc in instruction_sites(cpu, system, host, sites["checksum"]):
                with self.subTest(cpu=cpu, system=system, pc=pc):
                    changed = bytearray(host)
                    changed[pc] ^= 1
                    with self.assertRaises(ValueError):
                        Bridge(bytes(changed), cpu).parse(task, cpu, system)

    def test_crc_tails(self):
        src = self.work/"minimal.kn"
        src.write_text("task { proc main() { return 0; } }")
        for cpu, step in (("x86_64", 1), ("aarch64", 4)):
            work = self.work/("tail-"+cpu)
            work.mkdir()
            original, storage, entry = build.module(work, src, cpu)
            for padding in range(0, 8, step):
                with self.subTest(cpu=cpu, padding=padding):
                    data = bytearray(original[:-8]+bytes(padding)+original[-8:])
                    struct.pack_into("<Q", data, 16, len(data))
                    task = seal(bytes(data))
                    (work/"module.ksm").write_bytes(task)
                    obj = build.assemble(work, cpu, "linux", storage, entry, len(task), fast_crc=True)
                    host = obj.read_bytes()
                    sites, _, _ = Bridge(host, cpu).parse(task, cpu, "linux")
                    for fast in (True, False):
                        vm = Startup(self, (cpu, "linux", host, task, sites), fast)
                        reads = vm.trace_reads()
                        vm.run(b"", 0, 0, b"", 0)
                        vm.check_reads(reads)
