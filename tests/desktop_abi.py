"""Call the linked Kern bridge without invoking any desktop OS services."""
from pathlib import Path
import json
import struct
import sys
import tempfile
import unittest

import unicorn as uc
from unicorn import arm64_const, x86_const

# Direct execution puts tests/native.py ahead of the native package.
if sys.path and Path(sys.path[0]).resolve() == Path(__file__).resolve().parent:
    sys.path[0] = str(Path(__file__).resolve().parents[1])
from native.desktop.build import CPUS, ROOT, SYSTEMS, build, compile_module, module_object
from tools.desktop_bridge import check
from tests import windows_arguments

LOW, HIGH = -(1 << 63), (1 << 63) - 1
PAGE = 4096
CODE, INPUT, OUTPUT, STACK = (i << 32 for i in range(1, 5))
RETURN = CODE - 16
STACK_SIZE = (1 << 20) + (64 << 10)
TOP = STACK + STACK_SIZE - 64
CANARY = b"\xa5" * 8
RW = uc.UC_PROT_READ | uc.UC_PROT_WRITE


def linked_bridge(work, cpu, system, source, spec, flags):
    obj, arity = module_object(work, source, spec, cpu, system, flags)
    exe = work / ("program.exe" if system == "windows" else "program")
    SYSTEMS[system].build(work, cpu, obj, exe, arity)
    image = exe.read_bytes()
    module = (work / "module.kpm").read_bytes()
    raw = obj.read_bytes()

    # bridge.S starts with kern_run in the first text section. Locate it by
    # distance to the module, since the linker applies relocations in between.
    if system == "windows":
        section, name, field = 20, b".text", 20  # COFF PointerToRawData
    else:
        section, name, field = 32 + 72, b"__text", 48  # Mach-O section_64.offset
    if raw[section:section + 8].rstrip(b"\0") != name or image.count(module) != 1:
        raise AssertionError("could not locate unique Kern bridge")
    text, = struct.unpack_from("<I", raw, section + field)
    payload = raw.index(module, text) - text
    start = image.index(module) - payload
    if start < 0 or image[start:start + 16] != raw[text:text + 16]:
        raise AssertionError("linked bridge prologue changed")
    region = check(image, module, cpu, system)
    if (region.start, region.payload) != (start, start + payload):
        raise AssertionError("desktop checker and bridge object disagree on placement")
    return image[start:start + payload + len(module)], payload, arity


def caller(cpu, system, args):
    if cpu == "aarch64":
        vm = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        registers, prefix = arm64_const, "UC_ARM64_REG_"
        pc, sp, status, first, second = "PC", "SP", "W0", "X0", "X1"
        saved = [f"X{i}" for i in range(18, 30)] + [f"D{i}" for i in range(8, 16)]
    else:
        vm = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_64)
        registers, prefix = x86_const, "UC_X86_REG_"
        pc, sp, status = "RIP", "RSP", "EAX"
        first, second = ("RCX", "RDX") if system == "windows" else ("RDI", "RSI")
        saved = ["RBP", "RBX", "R12", "R13", "R14", "R15"]
        if system == "windows":
            saved += ["RSI", "RDI"] + [f"XMM{i}" for i in range(6, 16)]

    def reg(name):
        return getattr(registers, prefix + name)

    vm.mem_map(STACK, STACK_SIZE, RW)
    vm.mem_write(TOP, CANARY * 8)
    if cpu == "aarch64":
        vm.reg_write(reg(sp), TOP)
        vm.reg_write(reg("LR"), RETURN)
    else:
        vm.reg_write(reg(sp), TOP - 8)
        vm.mem_write(TOP - 8, struct.pack("<Q", RETURN))
    for i, name in enumerate(saved):
        value = 0x123456789abcdef0 + i
        vm.reg_write(reg(name), value | (value << 64) if name.startswith("XMM") else value)
    words = struct.pack(f"<{len(args)}q", *args)
    if words:
        vm.mem_map(INPUT, PAGE, uc.UC_PROT_READ)
        vm.mem_write(INPUT + PAGE - len(words), words)
    vm.mem_map(OUTPUT, PAGE, RW)
    vm.mem_write(OUTPUT, CANARY * 3)
    vm.reg_write(reg(first), INPUT + PAGE - len(words))
    vm.reg_write(reg(second), OUTPUT + 8)
    return vm, reg, pc, sp, status, saved


class DesktopABI(unittest.TestCase):
    def test_windows_console(self):
        for cpu in CPUS:
            with self.subTest(cpu=cpu), tempfile.TemporaryDirectory() as tmp:
                windows_arguments.exercise(Path(tmp), cpu, caller)

    def test_windows_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            windows_arguments.proof(Path(tmp))

    def call(self, cpu, system, code, args, expected, status=0, on_stack_read=None):
        vm, reg, pc, sp, status_reg, saved = caller(cpu, system, args)
        before = {name: vm.reg_read(reg(name)) for name in saved}
        vm.mem_map(CODE - PAGE, PAGE + ((len(code) + PAGE - 1) // PAGE) * PAGE,
                   uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        vm.mem_write(CODE, code)
        if on_stack_read:
            frame = reg("X29" if cpu == "aarch64" else "RBP")
            vm.hook_add(uc.UC_HOOK_MEM_READ, on_stack_read, frame, begin=STACK, end=TOP - 1)
        if status:
            vm.hook_add(uc.UC_HOOK_MEM_WRITE, lambda *_: self.fail("output write on failure"),
                        begin=OUTPUT, end=OUTPUT + 23)
        vm.emu_start(CODE, RETURN, count=1_000_000)
        self.assertEqual(vm.reg_read(reg(pc)), RETURN)
        self.assertEqual(vm.reg_read(reg(sp)), TOP)
        # Windows x64 reserves 32 bytes of caller stack for the callee.
        shadow = 32 if (cpu, system) == ("x86_64", "windows") else 0
        self.assertEqual(vm.mem_read(TOP + shadow, 64 - shadow), (CANARY * 8)[shadow:])
        for name, value in before.items():
            self.assertEqual(vm.reg_read(reg(name)), value, name)
        self.assertEqual(vm.reg_read(reg(status_reg)), status)
        word = CANARY if status else struct.pack("<q", expected)
        self.assertEqual(vm.mem_read(OUTPUT, 24), CANARY + word + CANARY)
        return vm

    def exercise(self, source, spec, cases, flags=("--order", "--no-solver")):
        for cpu in CPUS:
            for system in SYSTEMS:
                with self.subTest(cpu=cpu, system=system), tempfile.TemporaryDirectory() as tmp:
                    code, payload, arity = linked_bridge(Path(tmp), cpu, system, source, spec, flags)
                    for args, expected in cases:
                        with self.subTest(args=args):
                            self.assertEqual(arity, len(args))
                            self.call(cpu, system, code, args, expected)
                    entry, = struct.unpack_from("<I", code, payload + 12)
                    for offset in (payload + 12, payload + entry, len(code) - 1):
                        with self.subTest(corrupt=offset):
                            damaged = bytearray(code)
                            damaged[offset] ^= 1
                            self.call(cpu, system, bytes(damaged), cases[0][0], None, 65)

    def test_replace_bits(self):
        source = ROOT / "examples/replace-bits.kn"
        spec = ROOT / "examples/specs/replace-bits.kn"
        cases = [(45, 26, 15), (LOW, HIGH, 0), (HIGH, LOW, -1), (LOW, HIGH, HIGH)]
        for i in range(64):
            mask = LOW if i == 63 else 1 << i
            cases.extend(((0, -1, mask), (-1, 0, mask)))
        flags = ("--order", "--no-solver")
        for cpu in CPUS:
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                module, arity, _ = compile_module(work, source, spec, cpu, flags)
                self.assertEqual(arity, 3)
                for system in SYSTEMS:
                    output = work / system
                    build(source, spec, output, f"{cpu}-{system}", flags, word_proof=True)
                    image = output.read_bytes()
                    region = check(image, module, cpu, system)
                    code = image[region.start:region.payload + len(module)]
                    for x, y, mask in cases:
                        with self.subTest(cpu=cpu, system=system, x=x, y=y, mask=mask):
                            self.call(cpu, system, code, (x, y, mask), (x & ~mask) | (y & mask))

    def test_median(self):
        readings = [(9, 2, 6), (LOW, -42, HIGH), (HIGH, HIGH, LOW), (0, LOW, LOW)]
        self.exercise(ROOT / "examples/sensors.kn", ROOT / "examples/specs/median.kn",
                      [(args, sorted(args)[1]) for args in readings])

    def test_native_list(self):
        self.exercise(ROOT / "examples/prices.kn", ROOT / "examples/specs/prices.kn",
                      [((i,), value) for i, value in [(LOW, -1), (-1, -1), (0, 8), (1, 12),
                                                      (2, 14), (3, -1), (HIGH, -1)]], flags=())

    def test_rune_panel(self):
        paint = ROOT / "rune/paint"
        rows = json.loads((paint / "triangles.json").read_text())["cases"]["panel"]["owners"]
        cases = [((x, y), int(hit != ".")) for y, row in enumerate(rows) for x, hit in enumerate(row)]
        cases.extend([((2047, 2047), 0), ((2048, 0), -1), ((0, -1), -1)])
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "panel.kn"
            source.write_bytes((paint / "triangle.kn").read_bytes() + (paint / "panel.kn").read_bytes())
            self.exercise(source, paint / "panel.spec.kn", cases, flags=())

    def test_argument_order(self):
        self.exercise(ROOT / "bench/compact/between.kn", ROOT / "examples/specs/between.kn",
                      [((LOW, 0, HIGH), 1), ((HIGH, 0, LOW), 0), ((1, 1, 2), 1), ((1, 2, 1), 0)])

    def monitor_call(self, cpu, system, code, masks, status):
        original = 42
        healthy = struct.pack("<q", original) * 7
        slots = None

        def first_vote(vm, _access, address, _size, _value, frame_reg):
            nonlocal slots
            frame = vm.reg_read(frame_reg)
            # Both targets allocate locals downwards. In checked, triple
            # starts at FP-24 and quad at FP-56. The first read follows
            # both initializers and precedes the first vote.
            if slots is not None or address != frame - 24:
                return
            parent, = struct.unpack("<Q", vm.mem_read(frame, 8))
            self.assertTrue(STACK <= frame - 56 < frame < parent < TOP)
            slots = frame - 56
            self.assertEqual(vm.mem_read(slots, 56), healthy)
            base = frame - 24 if len(masks) == 3 else slots
            for i, mask in enumerate(masks):
                if mask:
                    vm.mem_write(base + 8 * i, struct.pack("<Q", original ^ mask))

        vm = self.call(cpu, system, code, (original,), original, status, first_vote)
        self.assertIsNotNone(slots, "missing protected read in nested frame")
        if status == 0:
            self.assertEqual(vm.mem_read(slots, 56), healthy)

    def test_nested_monitors(self):
        for cpu in CPUS:
            for system in SYSTEMS:
                with self.subTest(cpu=cpu, system=system), tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp)
                    source, spec = work / "monitor.kn", work / "spec.kn"
                    # Binding the result keeps main live across the call.
                    source.write_text(
                        "fn checked(x)={keep triple=x; keep[4] quad=x; "
                        "watch triple==x; watch quad==x; quad}\n"
                        "fn main(x)={let y=checked(x); y}\n")
                    spec.write_text("spec(x)=out==x")
                    code, payload, arity = linked_bridge(work, cpu, system, source, spec,
                                                         ("--order", "--no-solver"))
                    self.assertEqual(arity, 1)
                    entry, = struct.unpack_from("<I", code, payload + 12)
                    self.assertGreater(entry, 32)
                    for x in (LOW, 66, 67, HIGH):
                        with self.subTest(x=x):
                            self.call(cpu, system, code, (x,), x)
                    for split in ((1, 2, 0), (1, 1, 0, 0)):
                        copies = len(split)
                        cases = [(split, 66), ((1,) * copies, 67)]
                        for i in range(copies):
                            masks = [0] * copies
                            masks[i] = 1 << 63
                            cases.append((tuple(masks), 0))
                        for masks, status in cases:
                            with self.subTest(masks=masks, status=status):
                                self.monitor_call(cpu, system, code, masks, status)

    def test_zero_arity_result_distinct_from_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, spec = Path(tmp) / "constant.kn", Path(tmp) / "spec.kn"
            source.write_text("fn main()=65")
            spec.write_text("spec()=out==65")
            self.exercise(source, spec, [((), 65)], flags=())

    def test_checksum_branch_width(self):
        # At 15 inputs x86's checksum rejection branch needs a rel32.
        with tempfile.TemporaryDirectory() as tmp:
            source, spec = Path(tmp) / "ordered.kn", Path(tmp) / "spec.kn"
            for n in (8, 14, 15, 18):
                names = [f"a{i}" for i in range(n)]
                args = ",".join(names)
                source.write_text(f"fn main({args})=int({'<='.join(names)})")
                spec.write_text(f"spec({args})=out==int({'>='.join(reversed(names))})")
                self.exercise(source, spec, [(tuple(range(n)), 1), (tuple(reversed(range(n))), 0)], flags=())

    def test_max_arity(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, spec = Path(tmp) / "ordered.kn", Path(tmp) / "spec.kn"
            names = [f"a{i}" for i in range(32)]
            args = ",".join(names)
            source.write_text(f"fn main({args})=int({'<='.join(names)})")
            spec.write_text(f"spec({args})=out==int({'>='.join(reversed(names))})")
            ordered = [LOW, *range(-15, 15), HIGH]
            cases = [(ordered, 1)]
            for i in (0, 15, 30):
                swapped = ordered.copy()
                swapped[i], swapped[i + 1] = swapped[i + 1], swapped[i]
                cases.append((swapped, 0))
            self.exercise(source, spec, cases, flags=())


if __name__ == "__main__":
    unittest.main()
