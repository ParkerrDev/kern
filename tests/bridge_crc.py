"""Check the exact module read span on both feature paths, then inject single-bit errors."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import unicorn as uc
from unicorn import x86_const

from evaluation.builds.runner import crc32c
from native.desktop.build import CPUS, ROOT, assemble_bridge, module_object
from tests.desktop_abi import CANARY, CODE, OUTPUT, PAGE, RETURN, caller


def fixture(work, cpu, original, pad):
    # Leave all code and literals intact, vary the number of trailing data bytes.
    data = bytearray(original[:-8] + bytes(range(1, pad+1)) + original[-8:-4])
    struct.pack_into("<Q", data, 16, len(data)+4)
    data.extend(struct.pack("<I", crc32c(data)))
    (work / "module.kpm").write_bytes(data)
    entry, = struct.unpack_from("<I", data, 12)
    obj = assemble_bridge(work, cpu, "linux", 1, len(data), entry, True)
    text = work / "bridge.bin"
    subprocess.run(["llvm-objcopy", "--only-section=.text", "-O", "binary", obj, text], check=True)
    code = text.read_bytes()
    if not code.endswith(data):
        raise ValueError("embedded module changed")
    return code, len(code)-len(data)


def machine(cpu, fast, code, pos, args, result):
    vm, reg, pc, sp, status, saved = caller(cpu, "linux", args)
    vm.mem_map(CODE-PAGE, PAGE + ((len(code)+PAGE-1)//PAGE)*PAGE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
    vm.mem_write(CODE, code)
    if cpu == "x86_64":
        def cpuid(ucpu, _):
            if ucpu.reg_read(reg("EAX")) != 1:
                raise AssertionError("wrong CPUID leaf")
            ucpu.reg_write(reg("ECX"), (1 << 20) if fast else (1 << 19))
            return True
        vm.hook_add(uc.UC_HOOK_INSN, cpuid, None, 1, 0, x86_const.UC_X86_INS_CPUID)
    else:
        # Raw ELF text has a BL relocation for the getauxval call.
        probe = CODE + code.index(bytes.fromhex("00000094"), 0, pos)
        def getauxval(ucpu, address, size, _):
            if ucpu.reg_read(reg("X0")) != 16:
                raise AssertionError("wrong auxiliary vector key")
            ucpu.reg_write(reg("X0"), 128 if fast else 64)
            ucpu.reg_write(reg("LR"), address+size)
            ucpu.reg_write(reg("PC"), address+size)
        vm.hook_add(uc.UC_HOOK_CODE, getauxval, begin=probe, end=probe)
    state = vm.context_save()
    protected = {name: vm.reg_read(reg(name)) for name in [sp, *saved]}
    if cpu == "x86_64":
        protected[sp] += 8

    def run(healthy):
        vm.context_restore(state)
        vm.mem_write(OUTPUT+8, CANARY)
        vm.emu_start(CODE, RETURN, count=100000)
        if vm.reg_read(reg(pc)) != RETURN or vm.reg_read(reg(status)) != (0 if healthy else 65):
            raise AssertionError("incorrect exit or CRC status")
        if any(vm.reg_read(reg(k)) != value for k, value in protected.items()):
            raise AssertionError("caller state changed")
        if vm.mem_read(OUTPUT+8, 8) != (struct.pack("<q", result) if healthy else CANARY):
            raise AssertionError("incorrect output")
    return vm, run


class BridgeCRC(unittest.TestCase):
    def check_corruption(self, cpu, fast, code, pos, exhaustive, args=(1,), result=12):
        vm, run = machine(cpu, fast, code, pos, args, result)
        length = len(code)-pos-4
        reads = []
        hook = vm.hook_add(uc.UC_HOOK_MEM_READ,
                           lambda _, kind, addr, size, value, ctx: reads.append((addr-CODE-pos, size)),
                           begin=CODE+pos, end=CODE+len(code)-1)
        run(True)
        vm.hook_del(hook)
        width = 8 if fast else 1
        full = length - length % width
        expected = ([(i, width) for i in range(0, full, width)] +
                    [(i, 1) for i in range(full, length)] + [(length, 4)])
        self.assertEqual(reads[:len(expected)], expected)
        # Keep the very same mapped module after the first good call.
        # A cached integrity result or a read through the header must fail.
        def wrote(*_):
            self.fail("write on integrity failure")
        hook = vm.hook_add(uc.UC_HOOK_MEM_WRITE, wrote, begin=OUTPUT, end=OUTPUT+23)
        trials = 0
        for offset in range(pos, len(code)):
            bits = range(8) if exhaustive else (offset % 8,)
            for bit in bits:
                vm.mem_write(CODE+offset, bytes([code[offset] ^ (1 << bit)]))
                run(False)
                trials += 1
            vm.mem_write(CODE+offset, code[offset:offset+1])
        vm.hook_del(hook)
        run(True)
        return trials

    def test_dispatch(self):
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                module_object(work, ROOT/"examples/prices.kn", ROOT/"examples/specs/prices.kn",
                              cpu, "linux", ("--order", "--no-solver"))
                source = (work / "module.kpm").read_bytes()
                for pad in range(8):
                    code, pos = fixture(work, cpu, source, pad)
                    for fast in (True, False):
                        with self.subTest(cpu=cpu, pad=pad, fast=fast):
                            self.check_corruption(cpu, fast, code, pos, pad == 0)


if __name__ == "__main__":
    unittest.main()
