"""Replay APNG cases through the actual Windows and macOS stream entries."""

import argparse
from pathlib import Path
import struct
import sys
import tempfile

import unicorn as uc

# Import the native namespace before tests/native.py can shadow it.
if not __package__:
    sys.path[0] = str(Path(__file__).resolve().parents[1])
from rune import bundle
from rune.animated import replay
from rune.apng import cases, replay_apng
from rune.apng.build import source

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stream_abi import CANARY, CODE, INPUT, OUTPUT, PAGE, RETURN, RW, SCRATCH, TOP
from stream_abi import StreamABI, build, linked


def exercise(test, cpu, system, bridge, storage, task, probes):
    vm, reg, pc, sp, result, saved, arg = test.machine(cpu, system, bridge)
    vm.mem_map(INPUT, PAGE, uc.UC_PROT_READ)
    clear = vm.context_save()
    size = (storage + PAGE - 1) // PAGE * PAGE
    base = SCRATCH + size - (storage + 15) // 16 * 16
    padding = bytes([0x5A]) * (SCRATCH + size - base - storage)
    sentinel = CANARY * (PAGE // len(CANARY))
    draws = rejected = pixels = 0
    for program, name, data, expected in probes:
        if program != task:
            continue
        vm.context_restore(clear)
        # Each process receives a fresh, aligned arena. End its padding
        # and the input on unmapped boundaries and check unused output.
        vm.mem_map(SCRATCH, size, RW)
        if padding:
            vm.mem_write(base + storage, padding)
        src = INPUT + PAGE - len(data)
        test.assertLessEqual(len(data), PAGE)
        vm.mem_write(src, data)
        vm.mem_write(OUTPUT, sentinel)
        streams = (src, len(data), 0, OUTPUT + 8, PAGE - 16, 0)
        vm.mem_write(base + 32, struct.pack("<6Q", *streams))
        vm.reg_write(reg(arg), base)
        vm.emu_start(CODE, RETURN, count=20_000_000)
        test.assertEqual(vm.reg_read(reg(pc)), RETURN, name)
        test.assertEqual(vm.reg_read(reg(sp)), TOP, name)
        for register, value in saved.items():
            test.assertEqual(vm.reg_read(reg(register)), value, register)
        consumed, = struct.unpack("<Q", vm.mem_read(base + 48, 8))
        produced, = struct.unpack("<Q", vm.mem_read(base + 72, 8))
        test.assertEqual(consumed, len(data), name)
        test.assertLessEqual(produced, PAGE - 16, name)
        output = bytes(vm.mem_read(OUTPUT, PAGE))
        test.assertEqual(output[:8], CANARY)
        test.assertEqual(output[8 + produced:], sentinel[8 + produced:], name)
        replay.verify(program, name, data, expected, output[8:8 + produced], vm.reg_read(reg(result)))
        if padding:
            test.assertEqual(vm.mem_read(base + storage, len(padding)), padding)
        vm.mem_unmap(SCRATCH, size)
        if expected is None:
            rejected += 1
        else:
            draws += 1
            pixels += expected[0] * expected[1]
    return draws, rejected, pixels


def check(root, work):
    probes = list(cases.cases())
    test = StreamABI()
    for target, (cpu, system) in build.TARGETS.items():
        if system == "linux":
            continue
        totals = (0, 0, 0)
        for task in replay_apng.PROGRAMS:
            exe = task + (".exe" if system == "windows" else "")
            image = (root / target / exe).read_bytes()
            bundle.check_target(image, target)
            path = work / f"{task}.kn"
            path.write_text(source(png_disposal=task == "png-disposal"))
            module, storage, entry = build.module(work, path, cpu)
            bridge, _ = linked(work, cpu, system, module, storage, entry)
            test.assertEqual(image.count(bridge), 1, target)
            stats = exercise(test, cpu, system, bridge, storage, task, probes)
            print(target, task, *stats, flush=True)
            totals = tuple(map(sum, zip(totals, stats, strict=True)))
        test.assertEqual(totals, tuple(replay_apng.STATS[k] for k in ("draws", "rejected", "pixels")))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kits", type=Path)
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        check(args.kits, Path(folder))
