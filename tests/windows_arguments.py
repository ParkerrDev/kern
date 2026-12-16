"""Replay linked Windows console images with four kernel32 substitutes."""
import struct

import unicorn as uc

from native.desktop.build import ROOT, module_object, windows
from tests.linux_arguments import FLAGS, HIGH, LOW, cases, transitions
from tools import lean_replay
from tools.desktop_bridge import check

PAGE = 4096
IMPORTS = 5 << 32
END = 6 << 32
APIS = ("GetCommandLineW", "GetStdHandle", "WriteFile", "ExitProcess")
APP = '"C:\\a b\\μ.exe"\t'


def quoted(args):
    return APP.rstrip() + " " + "".join(f'"{v}"\t' for v in args)


def commands(n):
    if n == 32:
        ordered = (LOW, *range(-15, 15), HIGH)
        swapped = ordered[:15] + (0, -1) + ordered[17:]
        yield quoted(ordered), ordered, 1
        yield quoted(swapped), swapped, 0
        yield quoted(ordered[:-1]), None, None
        yield quoted((*ordered, 0)), None, None
        return
    for args, value in cases(n):
        command = APP + " ".join('"' + arg.decode("latin1") + '"' for arg in args)
        yield command, None if value is None else tuple(map(int, args)), value
    if n == 3:
        yield quoted((LOW, HIGH, -1)), (LOW, HIGH, -1), LOW
    if n == 1:
        for v in transitions():
            yield APP + str(v), (v,), v
        for bad in ('"1""2"', '1"2', '3\\4', '１', 'ı', '\ud831', '\udc31', '😀', '1\t2'):
            yield APP + bad, None, None
        yield '"open path 1', None, None
        yield ' \t' + APP + ' -0"0"41\t ', (-41,), -41
        yield 'tool ' + '0'*32761 + '7', (7,), 7
        # Synthetic inputs on either side of the host buffer limit.
        yield 'tool ' + '0'*32767 + '8', (8,), 8
        yield 'tool ' + '0'*32768 + '9', None, None


def wide(s):
    return s.encode("utf-16-le", "surrogatepass")


def proof(work):
    lean_replay.prepare(work, ("Decimal", "WordProof", "WordReplay", "WordStack",
                               "LinuxArguments", "LinuxOutput", "DesktopBridge", "WindowsArguments"))
    lines = ["import WindowsArguments", "open WindowsArguments"]
    for n in (0, 1, 3, 32):
        for command, args, _ in commands(n):
            if len(command) > 256:
                continue
            units = [x for x, in struct.iter_unpack("<H", wide(command))]
            want = "none" if args is None else f"some {list(args)}"
            lines.append(f"#guard start {n} {units} == {want}")
    names = ["WindowsArguments." + t for t in ("accepted", "exact_read", "invocation", "linked")]
    lines.extend(f"#print axioms {name}" for name in names)
    lean_replay.verify(work, "\n".join(lines), names)


def build(work, cpu, n):
    if n == 32:
        names = [f"a{i}" for i in range(n)]
        args = ",".join(names)
        source, spec = work / "ordered.kn", work / "spec.kn"
        source.write_text(f"fn main({args})=int({'<='.join(names)})")
        spec.write_text(f"spec({args})=out==int({'>='.join(reversed(names))})")
    elif n == 3:
        source, spec = ROOT / "examples/mask.kn", ROOT / "examples/specs/mask.kn"
    else:
        source, spec = work / "input.kn", work / "spec.kn"
        source.write_text("fn main(x) = x" if n else "fn main() = 42")
        spec.write_text("spec(x) = out == x" if n else "spec() = out == 42")
    obj, arity = module_object(work, source, spec, cpu, "windows", () if n == 32 else FLAGS)
    exe = work / "console.exe"
    windows.build(work, cpu, obj, exe, arity)
    image, module = exe.read_bytes(), (work / "module.kpm").read_bytes()
    if arity != n:
        raise AssertionError(arity)
    return image, check(image, module, cpu, "windows"), len(module)


def load(vm, image, bridge):
    """Map this linker's sections at their preferred addresses and bind imports by name."""
    pe, = struct.unpack_from("<I", image, 60)
    header = pe + 24
    base, = struct.unpack_from("<Q", image, header + 24)
    entry, = struct.unpack_from("<I", image, header + 16)
    table = header + struct.unpack_from("<H", image, pe + 20)[0]
    bridge_pc = None
    for i in range(struct.unpack_from("<H", image, pe + 6)[0]):
        size, va, raw, pos, flags = struct.unpack_from("<4I12xI", image, table + 40*i + 8)
        prot = uc.UC_PROT_READ
        if flags & 0x80000000:
            prot |= uc.UC_PROT_WRITE
        if flags & 0x20000000:
            prot |= uc.UC_PROT_EXEC
        vm.mem_map(base + va, (max(size, raw)+PAGE-1)//PAGE*PAGE, prot)
        vm.mem_write(base + va, image[pos:pos+raw])
        if pos <= bridge < pos+raw:
            bridge_pc = base + va + bridge - pos

    def read(rva, size):
        return bytes(vm.mem_read(base+rva, size))

    directory, = struct.unpack_from("<I", image, header + 120)
    lookup, _, _, dll, slots = struct.unpack("<5I", read(directory, 20))
    if read(dll, 13).lower() != b"kernel32.dll\0" or any(read(directory+20, 20)):
        raise AssertionError("unexpected DLL")
    names = []
    for i in range(len(APIS)):
        symbol, = struct.unpack("<Q", read(lookup+8*i, 8))
        name = read(symbol+2, 32).split(b"\0")[0].decode("ascii")
        names.append(name)
        vm.mem_write(base+slots+8*i, struct.pack("<Q", IMPORTS+16*APIS.index(name)))
    if set(names) != set(APIS) or any(read(lookup+8*len(names), 8)) or bridge_pc is None:
        raise AssertionError("unexpected console layout")
    return base+entry, bridge_pc


class Console:
    def __init__(self, caller, cpu, image, bridge, n):
        vm, reg, _, sp, _, _ = caller(cpu, "windows", ())
        self.vm, self.n = vm, n
        self.entry, bridge_pc = load(vm, image, bridge)
        self.arm = cpu == "aarch64"
        self.params = list(map(reg, ("X0", "X1", "X2", "X3", "X4") if self.arm else
                               ("RCX", "RDX", "R8", "R9")))
        self.result, self.sp = reg("X0" if self.arm else "RAX"), reg(sp)
        vm.mem_map(END-17*PAGE, 17*PAGE, uc.UC_PROT_READ)
        vm.mem_map(IMPORTS, PAGE, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        for i in range(len(APIS)):
            vm.mem_write(IMPORTS+16*i, bytes.fromhex("c0035fd6" if self.arm else "c3"))
        vm.hook_add(uc.UC_HOOK_CODE, self.api, begin=IMPORTS, end=IMPORTS+63)
        vm.hook_add(uc.UC_HOOK_CODE, self.capture, begin=bridge_pc, end=bridge_pc)
        self.context = vm.context_save()

    def capture(self, vm, *_):
        address = vm.reg_read(self.params[0])
        self.calls.append(struct.unpack(f"<{self.n}q", vm.mem_read(address, self.n*8)) if self.n else ())

    def api(self, vm, address, *_):
        args = [vm.reg_read(r) for r in self.params]
        if address == IMPORTS:
            vm.reg_write(self.result, self.pointer)
        elif address == IMPORTS+16:
            if args[0] & 0xffffffff != 0xfffffff5:
                raise AssertionError("expected stdout")
            vm.reg_write(self.result, 123)
        elif address == IMPORTS+32:
            if not self.arm:
                args.extend(struct.unpack("<Q", vm.mem_read(vm.reg_read(self.sp)+40, 8)))
            handle, data, size, count, async_ptr = args
            if handle != 123 or async_ptr or not 2 <= size <= 21:
                raise AssertionError(args)
            self.writes.append(bytes(vm.mem_read(data, size)))
            vm.mem_write(count, struct.pack("<I", size - (self.fault == "short")))
            vm.reg_write(self.result, int(self.fault != "error"))
        elif address == IMPORTS+48:
            self.exit = args[0] & 0xffffffff
            vm.emu_stop()
        else:
            raise AssertionError(address)

    def run(self, command, args, value, fault=None):
        self.vm.context_restore(self.context)
        self.fault, self.calls, self.writes, self.exit = fault, [], [], None
        data = wide(command) + b"\0\0"
        # End the NUL terminator at the last mapped byte to catch overreads.
        self.pointer = END-len(data)
        self.vm.mem_write(self.pointer, data)
        self.vm.emu_start(self.entry, 0, count=4_000_000)
        status = 64 if args is None else 65 if fault == "seal" else int(bool(fault))
        want = (status, [] if args is None else [args], [] if value is None else [f"{value}\n".encode()])
        got = self.exit, self.calls, self.writes
        if got != want:
            raise AssertionError((command[:80], len(command), fault, got, want))


def exercise(work, cpu, caller):
    for n in (0, 1, 3, 32):
        image, region, size = build(work, cpu, n)
        console = Console(caller, cpu, image, region.start, n)
        for command, args, value in commands(n):
            console.run(command, args, value)
        if n == 1:
            for fault in ("short", "error"):
                console.run(APP + str(LOW), (LOW,), LOW, fault)
            damaged = bytearray(image)
            damaged[region.payload+size-1] ^= 1
            corrupt = Console(caller, cpu, bytes(damaged), region.start, n)
            corrupt.run(APP + "65", (65,), None, "seal")
            corrupt.run(APP + "+1", None, None)
