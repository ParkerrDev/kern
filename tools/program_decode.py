"""Decode a bounded, acyclic subset of Kern's desktop calling convention."""
from dataclasses import dataclass
import struct

from . import arithmetic_replay as arithmetic
from . import module_replay as word
from .module_replay import require

MAX_MODULE = 16384
MAX_FUNCTIONS = 64
MAX_SLOTS = 256
MAX_CALL = 32
MAX_STACK = 1048576


@dataclass(frozen=True)
class Function:
    slots: int
    code: dict
    budget: int


@dataclass(frozen=True)
class Program:
    cpu: str
    functions: dict
    entry: int
    budget: int


def signed(value, bits):
    sign = 1 << (bits - 1)
    return (value ^ sign) - sign


class Decoder(word.Operands):
    """Positions are offsets in the module, including the 32 byte header."""

    def __init__(self, data, cpu):
        super().__init__(data, cpu, 0)
        self.pos = 32
        self.x86 = self.layout is word.X86
        self.ops = arithmetic.X86 if self.x86 else arithmetic.ARM
        self.functions = {}
        self.tables = {}

    def table(self, base, count):
        require(0 < count <= MAX_SLOTS and self.pos <= base and base % 8 == 0
                and base + count * 8 <= len(self.data), "invalid constant table extent")
        require(self.tables.setdefault(base, count) == count, "conflicting table bounds")
        values = struct.unpack_from(f"<{count}q", self.data, base)
        return "table", values

    def complete(self):
        if not self.tables:
            return self.pos == len(self.data)
        first = min(self.tables)
        require(self.pos <= first, "code overlaps constant table")
        if first - self.pos >= 8 or any(self.data[self.pos:first]):
            return False
        # All bytes after the alignment padding must belong to whole,
        # nonoverlapping lists. No jump or call may target this region.
        end = first
        for address, count in sorted(self.tables.items()):
            require(address == end, "overlapping or disjoint constant tables")
            end += 8 * count
        require(end == len(self.data), "unexpected bytes after constant tables")
        return True

    def expect(self, prefix):
        require(self.eat(bytes.fromhex(prefix)), f"unexpected encoding at {self.pos}")

    def prologue(self):
        if self.x86:
            require(self.eat(self.layout.enter[:-4]), "expected x86 frame")
            size = self.number(4)
            require(size % 8 == 0, "unaligned frame")
            slots = size // 8
        else:
            require(self.eat(self.layout.enter[:8]), "expected ARM frame")
            slots = self.offset(self.number(4))
            require(self.eat(self.layout.enter[-4:]), "expected stack adjustment")
        require(slots <= MAX_SLOTS, "oversized frame")
        return slots

    @staticmethod
    def offset(inst):
        require(inst & 0xffe0001f == 0xd2800002, "expected a word offset")
        return (inst >> 5) & 65535

    def target(self, call=False):
        pc, inst = self.pos, self.number(4)
        if self.x86:
            return pc + 4 + signed(inst, 32)
        require(inst >> 26 == (37 if call else 5), "unexpected ARM transfer")
        return pc + signed(inst & 0x3ffffff, 26) * 4

    def tail(self):
        # Final argument in the accumulator. The rest are popped in reverse
        # order into consecutive incoming slots before dismantling the frame.
        n = 1
        if self.x86:
            while self.eat(bytes.fromhex("8f85")):
                require(self.number(4) == 8 * (n + 2), "invalid tail slot")
                n += 1
            self.expect("c9e9")
        else:
            while self.eat(bytes.fromhex("808740f8")):
                require(self.number(4) == 0xf90003a0 + ((n + 2) << 10), "invalid tail slot")
                n += 1
            self.expect("fc031daa9d7bc1a8")
        return "tail", self.target(), n

    @staticmethod
    def memory(offset, store):
        require(offset % 8 == 0, "unaligned slot address")
        if offset > 0:
            require(not store and offset >= 16, "invalid argument access")
            return "arg", offset // 8 - 2
        require(offset < 0, "access to saved frame pointer")
        return ("store" if store else "load"), -offset // 8 - 1

    def intel(self):
        for opcode, name in (("4885c00f84", "zero"), ("4885c00f85", "nonzero"), ("e9", "jump")):
            if self.eat(bytes.fromhex(opcode)):
                return name, self.target()
        if self.eat(b"\xe8"):
            dest = self.target(call=True)
            self.expect("4881c4")
            size = self.number(4)
            require(size % 8 == 0, "bad call cleanup")
            return "call", dest, size // 8
        if self.eat(bytes.fromhex("48894510")):
            return self.tail()
        if self.eat(bytes.fromhex("483d")):
            n = self.number(4)
            self.expect("72020f0b0faee8")
            if self.eat(bytes.fromhex("488d0d")):
                offset = signed(self.number(4), 32)
                base = self.pos + offset
                self.expect("488b04c1")
                return self.table(base, n)
            self.expect("488b84c5")
            return "index", n, self.memory(signed(self.number(4), 32), True)[1]
        if self.eat(bytes.fromhex("488b45")):
            arg = self.memory(signed(self.number(1), 8), False)
            self.expect("483d")
            key = signed(self.number(4), 32)
            self.expect("48c7c1")
            value = signed(self.number(4), 32)
            self.expect("480f44c1")
            return "replace", arg, key, value
        store = self.eat(bytes.fromhex("488985"))
        if store or self.eat(bytes.fromhex("488b85")):
            return self.memory(signed(self.number(4), 32), store)
        return "lit", word.signed(self.x86_literal())

    def arm(self):
        for prefix, name in (("1f0000f141000054", "zero"), ("1f0000f140000054", "nonzero")):
            if self.eat(bytes.fromhex(prefix)):
                return name, self.target()
        inst = int.from_bytes(self.data[self.pos:self.pos+4], "little")
        if inst >> 26 == 5:
            return "jump", self.target()
        if inst >> 26 == 37:
            dest = self.target(call=True)
            adjust = self.number(4)
            require(adjust & 0xffc01fff == 0x9100039c, "bad call cleanup")
            return "call", dest, (adjust >> 13) & 511
        if self.eat(bytes.fromhex("a00b00f9")):
            return self.tail()
        inst = self.number(4)
        if inst & 0xffc003ff == 0xf100001f:
            self.expect("43000054000020d49f3f03d5df3f03d5")
            count = (inst >> 10) & 4095
            pc, address = self.pos, self.number(4)
            if address & 0x9f00001f == 0x10000002:
                # ADR uses the address of the instruction, then ADD
                # contributes the high page offset in multiples of 4096.
                delta = ((address >> 5) & 0x7ffff) * 4 + ((address >> 29) & 3)
                add = self.number(4)
                require(add & 0xffc003ff == 0x91400042, "invalid table address")
                base = pc + signed(delta, 21) + ((add >> 10) & 4095) * 4096
                self.expect("407860f8")
                return self.table(base, count)
            base = self.offset(address)
            self.expect("a20f02cb407860f8")
            return "index", count, base - 1
        if inst & 0xffe0001f == 0xd2800002:
            distance = 8 * self.offset(inst)
            if self.eat(bytes.fromhex("a20f02cb")):
                distance = -distance
            else:
                self.expect("a20f028b")
            store = self.eat(bytes.fromhex("400000f9"))
            if not store:
                self.expect("400040f9")
            return self.memory(distance, store)
        return "lit", word.signed(self.arm_literal(inst))

    def operation(self):
        if self.eat(self.layout.leave):
            return ("return",)
        if self.eat(self.layout.save):
            return ("save",)
        if self.eat(self.layout.swap):
            return ("swap",)
        extra = (("58", "pop"), ("489948f7f94889d0", "rem"),
                 ("489948f7f9", "div"), ("4883f001", "not")) if self.x86 else (
                 ("808740f8", "pop"), ("020cc19a4080019b", "rem"),
                 ("000cc19a", "div"), ("000040d2", "not"))
        for encoding, op in extra:
            if self.eat(bytes.fromhex(encoding)):
                return (op,)
        for encoding, op in self.ops.items():
            if self.eat(encoding):
                require(op not in (".median", ".watch"), "unsupported program operation")
                return tuple(s.lstrip(".") for s in op.split())
        return self.intel() if self.x86 else self.arm()

    def function(self):
        start = self.pos
        slots = self.prologue()
        code = {}
        frame, nested, tail = 16 + 8 * slots, 0, 0
        while self.pos < len(self.data):
            pc = self.pos
            op = self.operation()
            code[pc] = op
            if op[0] == "save":
                frame += 8
            if op[0] in ("call", "tail"):
                _, address, count = op
                require(address in self.functions, "expected an earlier function entry")
                require(0 < count <= MAX_CALL, "invalid call size")
                if op[0] == "call":
                    nested = max(nested, self.functions[address].budget)
                else:
                    tail = self.functions[address].budget
            if op[0] in ("tail", "return"):
                break
        else:
            raise ValueError("missing return")
        for pc, op in code.items():
            if op[0] in ("zero", "nonzero", "jump"):
                require(op[1] in code and op[1] > pc, "expected a forward instruction boundary")
        self.functions[start] = Function(slots, code, max(frame + nested, tail))


def decode(image, arity):
    require(40 < len(image) <= MAX_MODULE, "invalid program size")
    magic, machine, count, entry, length, budget = struct.unpack_from("<4sIIIQQ", image)
    require(magic == b"KPM1" and image[-8:-4] == b"KRN1" and length == len(image),
            "invalid program envelope")
    require(word.crc32c(image[:-4]) == int.from_bytes(image[-4:], "little"), "checksum mismatch")
    require(count == arity and machine in word.CPUS, "invalid argument count or CPU")
    cpu = word.CPUS[machine]
    parser = Decoder(image[:-8], cpu)
    # The x86 identity entry reads its only argument above the return
    # address and returns directly, without allocating a frame.
    if parser.x86 and count == 1 and parser.data[32:] == bytes.fromhex("488b442408c3"):
        parser.functions[32] = Function(0, {32: ("arg", 0), 37: ("return",)}, 0)
        parser.pos = len(parser.data)
    try:
        while not parser.complete():
            require(len(parser.functions) < MAX_FUNCTIONS, "too many functions")
            parser.function()
    except ValueError as exc:
        raise ValueError(f"{cpu} offset {parser.pos}: {exc}") from exc
    require(entry in parser.functions, "invalid program entry")
    needed = 320 + max(fn.budget for fn in parser.functions.values())
    require(needed <= budget <= MAX_STACK, "invalid stack budget")
    return Program(cpu, parser.functions, entry, budget)
