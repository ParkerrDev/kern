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
            self.expect("72020f0b0faee8488b84c5")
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
            base = self.offset(self.number(4))
            self.expect("a20f02cb407860f8")
            return "index", (inst >> 10) & 4095, base - 1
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
        extra = (("58", "pop"), ("489948f7f9", "div"), ("4883f001", "not")) if self.x86 else (
                 ("808740f8", "pop"), ("000cc19a", "div"), ("000040d2", "not"))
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
    try:
        while parser.pos < len(parser.data):
            require(len(parser.functions) < MAX_FUNCTIONS, "too many functions")
            parser.function()
    except ValueError as exc:
        raise ValueError(f"{cpu} offset {parser.pos}: {exc}") from exc
    require(entry in parser.functions, "invalid program entry")
    needed = 320 + max(fn.budget for fn in parser.functions.values())
    require(needed <= budget <= MAX_STACK, "invalid stack budget")
    return Program(cpu, parser.functions, entry, budget)
