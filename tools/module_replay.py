"""Common KPM1 envelope, operands and specification header for independent replay."""
from hashlib import sha256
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


# Hash only the fixed instructions and KRN1. Every omitted byte is a
# compiler fixup, checked below against the module and absolute file offsets.
# The second x86 caller is the archived desktop release's earlier CRC loop.
X86_CALLERS = {
    "7f45729111c3eb40b9b69b2798e8c0a9043166057ce61b8f8ec1de7894db3579",
    "c0ebbbabba92fdddbaa6dad20135e48bce8a4bd92981307a1565542b5cf04bc7",
}
ARM_CALLER = "05fc3fcfa2e8bcd0248d83423dbb4ed3b2fa48334c2903b85f5981da481f3948"


def linux_header(machine, entry, size):
    # One file-backed RX mapping at offset zero and a non-executable stack.
    elf = struct.pack("<16sHHIQQQI6H", b"\x7fELF\x02\x01\x01", 3, machine, 1, entry,
                      64, 0, 0, 64, 56, 2, 0, 0, 0)
    load = struct.pack("<II6Q", 1, 5, 0, 0, 0, size, size, 65536 if machine == 183 else 4096)
    stack = struct.pack("<II6Q", 0x6474e551, 6, 0, 0, 0, 0, 0, 16)
    return elf + load + stack


def x86_caller(stub, entry, arity, main):
    require(len(stub) == 342, "unexpected x86 caller size")
    base = struct.unpack_from("<i", stub, 3)[0]
    rel = struct.unpack_from("<i", stub, 248)[0]
    require(entry + 7 + base == 0, "unexpected x86 checksum base")
    require(stub[138:142] == arity, "unexpected x86 argument count")
    require(entry + 252 + rel == main, "unexpected x86 main call")
    fixed = stub[:3] + stub[7:138] + stub[142:248] + stub[252:]
    require(sha256(fixed).hexdigest() in X86_CALLERS, "unexpected x86 caller instructions")


def arm_caller(stub, entry):
    require(len(stub) == 360 and entry % 4 == 0, "unexpected ARM caller size or alignment")
    # ADRP X16 targets the ELF base from the page of the second instruction.
    insn = struct.unpack_from("<I", stub, 4)[0]
    require(insn & 0x9f00001f == 0x90000010, "unexpected ARM base instruction")
    pages = ((insn >> 5 & 0x7ffff) << 2) | (insn >> 29 & 3)
    if pages >= 1 << 20:
        pages -= 1 << 21
    require((entry + 4) // 4096 + pages == 0, "unexpected ARM checksum base")
    require(sha256(stub[:4] + stub[8:]).hexdigest() == ARM_CALLER, "unexpected ARM caller instructions")


def linux_frame(image, module, cpu, *, limit=MAX_LINUX_BYTES, module_entry=32):
    """Check the CLI wrapper and return the function bytes for independent replay."""
    require(176 < len(image) <= limit and len(module) >= 40, "unexpected Linux image size")
    machine, count, start = struct.unpack_from("<III", module, 4)
    require(machine in CPUS and CPUS[machine] == cpu and start == module_entry,
            "unexpected Linux module entry or CPU")
    entry = struct.unpack_from("<Q", image, 24)[0]
    require(image[:176] == linux_header(machine, entry, len(image)), "unexpected Linux image header")
    end = entry - (8 if cpu == "aarch64" else 0)
    main = 176 + start - 32
    require(176 <= main < end <= entry < len(image) - 4, "unexpected Linux entry")
    stub = image[entry:-4]
    if cpu == "aarch64":
        require(image[end:entry] == struct.pack("<II", count, main), "unexpected ARM entry metadata")
        arm_caller(stub, entry)
    else:
        x86_caller(stub, entry, module[8:12], main)
    require(crc32c(image[:-4]) == int.from_bytes(image[-4:], "little"), "Linux checksum mismatch")
    return image[176:end]
