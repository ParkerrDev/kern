"""Replay a corpus through a linked stream entry with guarded buffers."""

import struct

import unicorn as uc
from stream_abi import CANARY, CODE, INPUT, OUTPUT, PAGE, RETURN, RW, SCRATCH, TOP


def packets(
    test,
    cpu,
    system,
    bridge,
    storage,
    probes,
    *,
    input_size=PAGE,
    output_size=PAGE,
    steps=20_000_000,
    sessions=False,
):
    """Yield (name, request, expected, response, status) after checking ABI state."""
    vm, reg, pc, sp, result, saved, arg = test.machine(cpu, system, bridge)
    vm.mem_map(INPUT, input_size, uc.UC_PROT_READ)
    if output_size > PAGE:
        vm.mem_map(OUTPUT + PAGE, output_size - PAGE, RW)
    clear = vm.context_save()
    size = (storage + PAGE - 1) // PAGE * PAGE
    base = SCRATCH + size - (storage + 15) // 16 * 16
    padding = bytes([0x5A]) * (SCRATCH + size - base - storage)
    sentinel = CANARY * (output_size // len(CANARY))
    previous = None
    for name, data, expected in probes:
        vm.context_restore(clear)
        # Repeated names in session mode share the task arena. The CPU
        # context and stream cursors still start fresh on every call.
        if not sessions or previous != name:
            if previous is not None:
                vm.mem_unmap(SCRATCH, size)
            vm.mem_map(SCRATCH, size, RW)
            if padding:
                vm.mem_write(base + storage, padding)
        previous = name
        src = INPUT + input_size - len(data)
        test.assertLessEqual(len(data), input_size)
        vm.mem_write(src, data)
        vm.mem_write(OUTPUT, sentinel)
        streams = (src, len(data), 0, OUTPUT + 8, output_size - 16, 0)
        vm.mem_write(base + 32, struct.pack("<6Q", *streams))
        vm.reg_write(reg(arg), base)
        vm.emu_start(CODE, RETURN, count=steps)
        test.assertEqual(vm.reg_read(reg(pc)), RETURN, name)
        test.assertEqual(vm.reg_read(reg(sp)), TOP, name)
        for register, value in saved.items():
            test.assertEqual(vm.reg_read(reg(register)), value, register)
        (consumed,) = struct.unpack("<Q", vm.mem_read(base + 48, 8))
        (produced,) = struct.unpack("<Q", vm.mem_read(base + 72, 8))
        test.assertEqual(consumed, len(data), name)
        test.assertLessEqual(produced, output_size - 16, name)
        output = bytes(vm.mem_read(OUTPUT, output_size))
        test.assertEqual(output[:8], CANARY)
        test.assertEqual(output[8 + produced :], sentinel[8 + produced :], name)
        if padding:
            test.assertEqual(vm.mem_read(base + storage, len(padding)), padding)
        yield name, data, expected, output[8 : 8 + produced], vm.reg_read(reg(result))
    if previous is not None:
        vm.mem_unmap(SCRATCH, size)
