"""Run the Windows /test entry point under Unicorn without creating a window."""
import struct
import tempfile
import unittest
from pathlib import Path

import unicorn as uc
from unicorn import arm64_const as arm
from unicorn import x86_const as x86

from .build import build


def pe_image(data, machine):
    pe, = struct.unpack_from("<I", data, 60)
    signature, cpu, count, opt_size = struct.unpack_from("<4sHH12xH", data, pe)
    opt = pe + 24
    magic, entry, base, size, subsystem = struct.unpack_from("<H14xI4xQ24xI8xH", data, opt)
    if (signature, cpu, magic, subsystem) != (b"PE\0\0", machine, 0x20b, 2):
        raise AssertionError("expected a Win64 GUI executable")
    image = bytearray(size)
    for index in range(count):
        address, length, offset = struct.unpack_from("<III", data, opt + opt_size + 40*index + 12)
        image[address:address+length] = data[offset:offset+length]
    imports, = struct.unpack_from("<I", data, opt + 120)
    return image, base, base + entry, imports


def replay(cpu, data, command, arm_crc=False):
    stub, stack = 0x100000, 0x200000
    if cpu == "aarch64":
        vm = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        machine, pc, status = 0xaa64, arm.UC_ARM64_REG_PC, arm.UC_ARM64_REG_W0
        vm.reg_write(arm.UC_ARM64_REG_SP, stack + 0x200000)
        # GetCommandLineW returns the pointer at stub+64.
        thunk = bytes.fromhex("00020010 c0035fd6")  # adr x0, .+64 / ret
    else:
        vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
        machine, pc, status = 0x8664, x86.UC_X86_REG_RIP, x86.UC_X86_REG_ECX
        vm.reg_write(x86.UC_X86_REG_RSP, stack + 0x200000 - 40)
        thunk = b"\x48\xb8" + struct.pack("<Q", stub + 64) + b"\xc3"
    image, base, entry, table = pe_image(data, machine)
    # Window services stay unmapped during display-free replay.
    exports = {b"GetCommandLineW": stub, b"ExitProcess": stub + 32}
    if cpu == "aarch64":
        exports[b"IsProcessorFeaturePresent"] = stub + 16
        # cmp w0, #31 / cset w0, eq (or mov w0, #0) / ret
        capability = 0x1a9f17e0 if arm_crc else 0x52800000
        thunk = thunk.ljust(16, b"\0") + struct.pack("<III", 0x71007c1f, capability, 0xd65f03c0)
    while True:
        lookup, slot = struct.unpack_from("<I12xI", image, table)
        if not lookup:
            break
        while (name := struct.unpack_from("<Q", image, lookup)[0]):
            symbol = bytes(image[name+2:image.index(0, name+2)])
            struct.pack_into("<Q", image, slot, exports.get(symbol, 0))
            lookup += 8
            slot += 8
        table += 20
    vm.mem_map(base, len(image))
    vm.mem_write(base, bytes(image))
    vm.mem_map(stack, 0x200000, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
    vm.mem_map(stub, 4096, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    vm.mem_write(stub, thunk)
    vm.mem_write(stub + 64, (command + "\0").encode("utf-16le"))
    vm.emu_start(entry, stub + 32, timeout=20_000_000)
    if vm.reg_read(pc) != stub + 32:
        raise AssertionError("the application did not return via ExitProcess")
    return vm.reg_read(status)


class Windows(unittest.TestCase):
    def test_entry(self):
        for cpu in ("x86_64", "aarch64"):
            with self.subTest(cpu=cpu), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "Rune Lights.exe"
                build(cpu, path)
                data = path.read_bytes()
                build(cpu, path)
                self.assertEqual(path.read_bytes(), data)
                command = '"Rune Lights.exe" /test'
                self.assertEqual(replay(cpu, data, command), 0)
                if cpu == "aarch64":
                    self.assertEqual(replay(cpu, data, command, arm_crc=True), 0)
                self.assertEqual(replay(cpu, data, command + " extra"), 64)
                damaged = bytearray(data)
                damaged[damaged.index(b"KPM1")+32] ^= 1
                self.assertEqual(replay(cpu, damaged, command), 1)


if __name__ == "__main__":
    unittest.main()
