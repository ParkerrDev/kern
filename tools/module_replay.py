"""Common KPM1 envelope, operands and specification header for independent replay."""
import re
import struct
from dataclasses import dataclass

LIMIT = 1 << 63
MASK = 2 * LIMIT - 1
MAX_BYTES = 4096
MAX_LINUX_BYTES = 16384
MAX_DEPTH = 48
MAX_ARGS = 8
CPUS = {62: "x86_64", 183: "aarch64"}
OPS = {b"bit": "band", b"bor": "bor", b"bxor": "bxor", b"bnot": "bnot"}
RESERVED = set(b"""fn law never def raw req ens let prove if else true false asm bytes
fold in inv len keep watch both enum match out""".split())
IDENT = rb"[a-zA-Z_][a-zA-Z_0-9]*"
TOKEN = re.compile(rb"[ \t\r\n]*(" + IDENT + rb"|[0-9]+|==|!=|<=|>=|&&|[(){};,=<>+*-])")


def require(value, message):
    if not value:
        raise ValueError(message)


def signed(x):
    x &= MASK
    return x if x < LIMIT else x - 2 * LIMIT


class Reader:
    """Propose an expression. Lean separately checks its spelling against every source byte."""

    def __init__(self, source):
        self.source = source.rstrip(b" \t\r\n")
        self.pos = 0
        self.names = []
        self.take(b"spec")
        self.take(b"(")
        name = self.take()
        while name != b")":
            require(re.fullmatch(IDENT, name) and name not in RESERVED and name not in self.names,
                    "expected a distinct parameter name")
            self.names.append(name)
            require(len(self.names) <= MAX_ARGS, "too many parameters")
            delim = self.take()
            if delim == b")":
                break
            require(delim == b",", "expected a comma")
            name = self.take()
            require(name != b")", "trailing parameter comma")
        self.take(b"=")

    def take(self, expected=None):
        match = TOKEN.match(self.source, self.pos)
        require(match and (expected is None or expected == match[1]),
                f"unexpected specification token at byte {self.pos}")
        self.pos = match.end()
        return match[1]


@dataclass(frozen=True)
class Layout:
    enter: bytes
    leave: bytes
    save: bytes
    swap: bytes
    operations: dict


def layout(enter, leave, save, swap, operations):
    return Layout(*map(bytes.fromhex, (enter, leave, save, swap)),
                  {bytes.fromhex(k): op for k, op in zip(operations, OPS.values(), strict=True)})


X86 = layout("554889e54881ec00000000", "c9c3", "50", "4889c158",
             ("4821c8", "4809c8", "4831c8", "48f7d0"))
ARM = layout("9d7bbfa9 fd031caa 020080d2 9c0f02cb",
             "fc031daa 9d7bc1a8 c0035fd6", "808f1ff8", "e10300aa808740f8",
             ("0000018a", "000001aa", "000001ca", "e00320aa"))


class Operands:
    def __init__(self, data, cpu, arity):
        self.data, self.pos, self.arity = data, 0, arity
        self.layout = X86 if cpu == "x86_64" else ARM
        self.saves = 0

    def eat(self, prefix):
        if not self.data.startswith(prefix, self.pos):
            return False
        self.pos += len(prefix)
        return True

    def number(self, size):
        end = self.pos + size
        require(end <= len(self.data), "incomplete operand")
        x = int.from_bytes(self.data[self.pos:end], "little")
        self.pos = end
        return x

    def load(self, offset):
        index = self.arity + 1 - offset // 8
        require(offset % 8 == 0 and 0 <= index < self.arity, "invalid argument displacement")
        return index

    def x86_literal(self):
        if self.eat(bytes.fromhex("48c7c0")):
            value = self.number(4)
            return value if value < 2**31 else value + 2**64 - 2**32
        require(self.eat(bytes.fromhex("48b8")), "expected a word load")
        return self.number(8)

    def arm_literal(self, inst):
        require(inst & 0xffe0001f == 0xd2800000, "expected a wide move")
        value = (inst >> 5) & 65535
        for i in range(1, 4):
            word = int.from_bytes(self.data[self.pos:self.pos+4], "little")
            if word & 0xffe0001f != 0xf2800000 + (i << 21):
                break
            value |= ((self.number(4) >> 5) & 65535) << (16*i)
        return value


def crc32c(data):
    state = 0xffffffff
    for b in data:
        state ^= b
        for _ in range(8):
            state = (state >> 1) ^ (0x82f63b78 if state & 1 else 0)
    return state ^ 0xffffffff


def envelope(data, names):
    require(40 <= len(data) <= MAX_BYTES, "expected a complete KPM1 word module")
    magic, machine, arity, entry, length, budget = struct.unpack_from("<4sIIIQQ", data)
    require(magic == b"KPM1" and data[-8:-4] == b"KRN1" and length == len(data),
            "invalid KPM1 envelope")
    require(crc32c(data[:-4]) == int.from_bytes(data[-4:], "little"), "checksum mismatch")
    require(machine in CPUS and arity == len(names) and entry == 32, "unexpected CPU, arity or entry")
    return CPUS[machine], budget


def linux_frame(image, module, cpu):
    """Extract the direct ELF body up to the entry stub, excluding ARM metadata."""
    require(176 < len(image) <= MAX_LINUX_BYTES and image[:6] == b"\x7fELF\x02\x01" and
            CPUS.get(int.from_bytes(image[18:20], "little")) == cpu, "unexpected Linux image")
    entry = int.from_bytes(image[24:32], "little")
    trailer = module[8:12] + struct.pack("<I", 176) if cpu == "aarch64" else b""
    end = entry - len(trailer)
    require(176 < end <= entry < len(image) and image[end:entry] == trailer,
            "unexpected Linux entry or metadata")
    return image[176:end]
