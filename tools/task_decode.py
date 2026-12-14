"""Decode native Todo procedures and branch only between complete operations."""
from dataclasses import dataclass

from .module_replay import require, signed
from .program_decode import Decoder, signed as extend


@dataclass(frozen=True)
class Region:
    reject: int
    identity: int
    retarget: int
    remove: int
    activate: int
    highlight: int
    cancel: int
    pointer: int
    end: int


# Entry points in the externally checked KSM1 images, relative to the header.
REGIONS = {
    "x86_64": Region(0x1fe9, 0x22c7, 0x23dd, 0x251a, 0x2823, 0x2eee, 0x2fdf, 0x3048, 0x331e),
    "aarch64": Region(0x2d90, 0x315c, 0x333c, 0x3534, 0x39fc, 0x452c, 0x46b4, 0x4750, 0x4bfc),
}


class TaskDecoder(Decoder):
    """Only complete operations are branch targets, never bytes inside a lowering."""

    wide_fields = False

    def __init__(self, image, cpu):
        super().__init__(image, cpu)
        self.cpu = cpu
        self.region = REGIONS[cpu]
        self.pos = self.region.reject
        self.expect("41ff6708" if self.x86 else "500740f900021fd6")
        self.copies = []
        self.zero_args = {self.region.cancel}

    def sequence(self, encoding):
        return self.eat(bytes.fromhex(encoding))

    def trap(self, prefix):
        self.expect(prefix)
        require(self.target() == self.region.reject, "wrong range failure target")

    def x_copy(self):
        # Pop the seven arguments, jump over the helper, call its first byte.
        self.expect("415a 4159 4158 59 5a 5e 5f e9")
        call = self.target()
        start = self.pos
        # Check offset <= capacity and length <= capacity - offset for both spans.
        self.expect("4829d6 7253 4939f2 774e 4d29c8 7249 4d39c2 7744")
        # Advance the pointers. An unsigned difference below length goes backward.
        self.expect("4801d7 4a8d3409 4c89d1 4889f8 4829f0 742f 4839c8 7204")
        loop = self.pos
        self.expect("f3a4 eb26")  # rep movsb, then the zero return
        # The edit proof excludes the descending arm. It has no incoming
        # edges from the checked path if dst < src and both spans fit.
        self.pos += 38
        self.expect("31c0 c3 48c7c0ffffffff c3")
        require(self.pos == call, "wrong copy skip")
        self.expect("e8")
        require(self.target(True) == start, "wrong copy call")
        self.trap("4885c0 0f88")
        self.copies.append((start, loop, 1))
        return ("move",)

    def arm_copy(self):
        self.expect("868740f8 858740f8 848740f8 838740f8 828740f8 818740f8 808740f8")
        call = self.target()
        start = self.pos
        self.expect("5f0001eb 48050054 210002cb df0001eb e8040054")
        self.expect("bf0004eb a8040054 840005cb df0004eb 48040054")
        self.expect("0000028b 6300058b 010003cb 3f0006eb c3010054")
        loop = self.pos
        # cmp x6,16. When short, branch to cbz x6. Otherwise load then
        # store a pair with postincrements, subtract 16 and jump back.
        self.expect("df4000f1 a3000054 6108c1a8 010881a8 c64000d1 fbffff17 a60000b4")
        self.pos += 16   # scalar tail unreachable for multiples of 16
        self.expect("000080d2 c0035fd6")
        self.pos += 60   # descending arm unreachable for this edit
        self.expect("00008092 c0035fd6")
        require(self.pos == call and self.target(True) == start, "wrong copy transfer")
        self.trap("4000f8b6")
        self.copies.append((start, loop, 16))
        return ("move",)

    def x_field(self, store):
        self.expect("4881f9")
        count = self.number(4)
        self.trap("0f83")
        self.expect("4869c9")
        stride = extend(self.number(4), 32)
        self.expect("498d940f")
        base = extend(self.number(4), 32)
        if not store:
            if self.wide_fields and self.sequence("488b02"):
                return "field", base, stride, count, 8
            if self.sequence("486302"):
                return "field_i32", base, stride, count, 4
            self.expect("8b02")
            return "field", base, stride, count, 4
        if self.sequence("4863c8"):
            self.trap("4839c1 0f85")
            self.expect("8902")
            return "write_i32", base, stride, count, 4
        wide = self.sequence("488902")
        if not wide:
            self.trap("89c1 4839c1 0f85")
            self.expect("8902")
        return "write", base, stride, count, 8 if wide else 4

    def x_compare(self, rhs):
        for code, op in (("0f94", "="), ("0f95", "distinct"), ("0f9c", "<"),
                         ("0f9d", ">="), ("0f9f", ">")):
            if self.sequence(code):
                self.expect("c00fb6c0")
                return "test", op, rhs
        for code, op in (("0f84", "="), ("0f85", "distinct"), ("0f8c", "<"),
                         ("0f8d", ">="), ("0f8e", "<="), ("0f8f", ">")):
            if self.sequence(code):
                return "branch", self.target(), op, rhs
        raise ValueError(f"unknown x86 condition at {self.pos}")

    def intel_task(self):
        if self.data.startswith(b"\x41\x5a", self.pos):
            return self.x_copy()
        if self.sequence("498d97"):
            base = extend(self.number(4), 32)
            if self.sequence("4889d0"):
                return "base", base
            if self.sequence("488902"):
                return "put", base
            self.expect("488b02")
            return "get", base
        if self.sequence("4889c1"):
            return self.x_field(False)
        if self.sequence("59"):
            return self.x_field(True)
        if self.sequence("483d00000100"):
            self.trap("0f87")
            self.expect("486bc010")
            return ("scale",)
        if self.sequence("483d"):
            return self.x_compare(extend(self.number(4), 32))
        if self.sequence("4885c0"):
            return self.x_compare(0)
        if self.sequence("4839c8"):
            return self.x_compare(None)
        if self.sequence("483b85"):
            return self.x_compare(self.memory(extend(self.number(4), 32), False))
        for code, op in (("488b85", "load"), ("488985", "store"),
                         ("482b85", "-"), ("480faf85", "*")):
            if self.sequence(code):
                slot = self.memory(extend(self.number(4), 32), op == "store")
                if op in ("load", "store"):
                    return slot
                self.trap("0f80")
                return "math", op, slot
        if self.sequence("4829c8"):
            self.trap("0f80")
            return "math", "-", None
        if self.sequence("4869c0"):
            n = extend(self.number(4), 32)
            self.trap("0f80")
            return "math", "*", n
        if self.sequence("4805"):
            n = extend(self.number(4), 32)
            self.trap("0f80")
            return "math", "+", n
        if self.sequence("480fafc1"):
            self.trap("0f80")
            return "math", "*", None
        if self.sequence("4899 48c1ea3f 4801d0 48c1f801"):
            return ("half",)
        if self.sequence("4899 48c1ea3f 4801d0 482501000000 4829d0"):
            return ("mod2",)
        if self.sequence("4899 48c1ea3c 4801d0 48250f000000 4829d0"):
            return ("mod16",)
        if self.sequence("e9"):
            return "jump", self.target()
        if self.sequence("e8"):
            target = self.target(True)
            if target in self.zero_args:
                return "call", target, 0
            self.expect("4881c4")
            size = self.number(4)
            require(size % 8 == 0, "misaligned task call")
            return "call", target, size // 8
        return "lit", signed(self.x86_literal())

    def arm_const(self, reg):
        word = self.number(4)
        require(word & 0xffe0001f == 0xd2800000 + reg, "expected ARM offset")
        value = (word >> 5) & 65535
        high = int.from_bytes(self.data[self.pos:self.pos+4], "little")
        if high & 0xffe0001f == 0xf2a00000 + reg:
            value += ((self.number(4) >> 5) & 65535) << 16
        return value

    def arm_field(self, store):
        count = self.arm_const(3)
        self.trap("3f0003eb 43000054")
        base = self.arm_const(2)
        self.expect("4203028b")
        stride = self.arm_const(3)
        self.expect("2208039b")
        if not store:
            if self.wide_fields and self.sequence("400040f9"):
                return "field", base, stride, count, 8
            if self.sequence("400080b9"):
                return "field_i32", base, stride, count, 4
            self.expect("400040b9")
            return "field", base, stride, count, 4
        if self.sequence("037c4093"):
            self.trap("7f0000eb 40000054")
            self.expect("400000b9")
            return "write_i32", base, stride, count, 4
        wide = self.sequence("400000f9")
        if not wide:
            self.trap("e303002a 7f0000eb 40000054")
            self.expect("400000b9")
        return "write", base, stride, count, 8 if wide else 4

    def arm_task(self):
        word = int.from_bytes(self.data[self.pos:self.pos+4], "little")
        if word == 0xf8408786:
            return self.arm_copy()
        if word & 0xffe0001f == 0xd2800002:
            distance = self.arm_const(2)
            if self.sequence("4203028b"):
                if self.sequence("e00302aa"):
                    return "base", distance
                if self.sequence("400000f9"):
                    return "put", distance
                self.expect("400040f9")
                return "get", distance
            if self.sequence("a20f02cb"):
                distance = -distance
            else:
                self.expect("a20f028b")
            store = self.sequence("400000f9")
            if not store:
                self.expect("400040f9")
            return self.memory(8 * distance, store)
        if self.sequence("e10300aa"):
            return self.arm_field(False)
        if self.sequence("818740f8"):
            return self.arm_field(True)
        if self.sequence("1f4040f1"):
            self.trap("49000054")
            self.expect("00ec7cd3")
            return ("scale",)
        if self.sequence("1f0000f1"):
            if self.sequence("41000054"):
                return "branch", self.target(), "=", 0
            self.expect("40000054")
            return "branch", self.target(), "distinct", 0
        if self.sequence("400000b4"):
            return "branch", self.target(), "distinct", 0
        if self.sequence("1f0001eb"):
            for code, op in (("e0179f9a", "="), ("e0079f9a", "distinct"), ("e0a79f9a", "<"),
                             ("e0b79f9a", ">="), ("e0c79f9a", "<="), ("e0d79f9a", ">")):
                if self.sequence(code):
                    return "test", op, None
            raise ValueError("unknown ARM test")
        for code, op in (("000001ab 47000054", "+"), ("000001eb 47000054", "-"),
                         ("027c419b 007c019b 5ffc80eb 40000054", "*")):
            if self.sequence(code):
                self.trap("")
                return "math", op, None
        if self.sequence("01fc7f93 21fc7fd3 0000018b 00fc4193"):
            return ("half",)
        if self.sequence("01fc7f93 21fc7fd3 0000018b 00004092 000001cb"):
            return ("mod2",)
        if self.sequence("01fc7f93 21fc7cd3 0000018b 000c4092 000001cb"):
            return ("mod16",)
        if word >> 26 == 5:
            return "jump", self.target()
        if word >> 26 == 37:
            target = self.target(True)
            if target in self.zero_args:
                return "call", target, 0
            adjust = self.number(4)
            require(adjust & 0xffc01fff == 0x9100039c, "bad ARM task cleanup")
            return "call", target, (adjust >> 13) & 511
        return "lit", signed(self.arm_literal(self.number(4)))

    def instructions(self, start, end, slots):
        self.pos = start
        require(self.prologue() == slots, "wrong task frame size")
        ops = {}
        while self.pos < end:
            pc = self.pos
            require(len(ops) < 512, "oversized task block")
            for prefix, kind in ((self.layout.leave, "return"), (self.layout.save, "save"),
                                 (self.layout.swap, "swap")):
                if self.eat(prefix):
                    ops[pc] = (kind,)
                    break
            else:
                ops[pc] = self.intel_task() if self.x86 else self.arm_task()
        require(self.pos == end and ops[pc] == ("return",), "bad task return")
        return ops

    def block(self, start, end, slots):
        ops = self.instructions(start, end, slots)
        for pc, op in ops.items():
            if op[0] in ("branch", "jump"):
                require((op[1] in ops and pc < op[1]) or
                        (op[0] == "branch" and op[1] == self.region.reject),
                        "transfer outside checked control flow")
        return ops
