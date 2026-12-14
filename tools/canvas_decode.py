"""Recover complete native Todo drawing operations, including register-resident loop counters."""
from dataclasses import dataclass

from .module_replay import require
from .program_decode import signed
from .task_decode import TaskDecoder
from .todo_update import UPDATE


@dataclass(frozen=True)
class Drawing:
    colors: int
    emit: int
    label: int
    fade: int
    row: int
    listing: int
    draw: int


DRAWING = {
    "x86_64": Drawing(0x1f35, 0x3603, 0x38f3, 0x3b94, 0x3d11, 0x4243, 0x4770),
    "aarch64": Drawing(0x2c4c, 0x50d0, 0x55c4, 0x5948, 0x5bb4, 0x63c4, 0x6a5c),
}
CANVAS, CAPACITY, ITEMS = 0x100298, 7684, 0x102150
COLORS = (0x121314, 0x1c1d20, 0xeff0f2, 0xa2a5aa, 0x262728, 0x303033,
          0x4392f7, 0x6da8fa, 0x4a4c51)
TITLES = (b"Write the view", b"Run it headless", b"Ship it", b"Todo ", b"Remove", b"Add a todo", b"Timed curves")
TEXT = tuple(b"".join(title+b"\0" for title in TITLES))
STARTS = tuple(sum(len(t)+1 for t in TITLES[:i]) for i in range(len(TITLES)))


class CanvasDecoder(TaskDecoder):
    wide_fields = True

    def __init__(self, data, cpu):
        super().__init__(data, cpu)
        self.at = DRAWING[cpu]
        stride = 20 if self.x86 else 36
        self.palette = {self.at.colors+i*stride: value for i, value in enumerate(COLORS)}
        self.zero_args.update(self.palette)
        self.registers = 0
        for pc, value in self.palette.items():
            require(list(self.block(pc, pc+stride, 0).values()) == [("lit", value), ("return",)],
                    "wrong native palette")
        require(pc+stride == self.region.reject, "wrong palette extent")

    def code(self, name):
        start, end, slots = {
            "emit": (self.at.emit, self.at.label, 1),
            "label": (self.at.label, self.at.fade, 3),
            "fade": (self.at.fade, self.at.row, 4),
            "row": (self.at.row, self.at.listing, 5),
            "list": (self.at.listing, self.at.draw, 6),
            "draw": (self.at.draw, UPDATE[self.cpu][0], 5),
        }[name]
        self.registers = slots if name in ("label", "list") else 0
        if name in ("emit", "row", "draw"):
            return self.block(start, end, slots)
        ops = self.instructions(start, end, slots)
        for op in ops.values():
            if op[0] in ("branch", "jump", "repeat"):
                fault = op[0] == "branch" and op[1] == self.region.reject
                require(op[1] in ops or fault, "jump into or outside drawing operation")
        return ops

    def spill(self):
        # Only the live prefix is saved. No branch can land inside a
        # spill, call, reload or stack adjustment.
        if self.x86:
            stores = ("4c8945f8", "4c894df0", "4c8955e8", "4c895de0", "48897dd8", "488975d0")
            loads = ("4c8b45f8", "4c8b4df0", "4c8b55e8", "4c8b5de0", "488b7dd8", "488b75d0")
        else:
            stores = ("a9831ff8", "aa031ff8", "ab831ef8", "ac031ef8", "ad831df8", "ae031df8")
            loads = ("a9835ff8", "aa035ff8", "ab835ef8", "ac035ef8", "ad835df8", "ae035df8")
        count = 1
        while count < self.registers and self.sequence(stores[count]):
            count += 1
        if self.x86:
            self.expect("e8")
        target = self.target(True)
        self.expect("".join(loads[:count]))
        if self.x86:
            self.expect("4881c4")
            size = self.number(4)
            require(size % 8 == 0 and size <= 56, "bad drawing argument frame")
            argc = size//8
        else:
            adjust = self.number(4)
            require(adjust & 0xffc01fff == 0x9100039c, "bad drawing argument cleanup")
            argc = adjust >> 13 & 511
        return "preserve", target, argc, count

    def local(self):
        put = ("4989c0", "4989c1", "4989c2", "4989c3", "4889c7", "4889c6")
        get = ("4c89c0", "4c89c8", "4c89d0", "4c89d8", "4889f8", "4889f0")
        if self.sequence("4c8945f8" if self.x86 else "a9831ff8"):
            return self.spill()
        for i in range(self.registers):
            if self.sequence(put[i] if self.x86 else f"{233+i:02x}0300aa"):
                return "bind", i
            if self.sequence(get[i] if self.x86 else f"e003{9+i:02x}aa"):
                return "use", i
        return None

    def x_drawing(self):
        if self.sequence("4801c8"):
            self.trap("0f80")
            return "math", "+", None
        if self.sequence("482d"):
            value = signed(self.number(4), 32)
            self.trap("0f80")
            return "math", "-", value
        if self.sequence("4821c8"):
            return ("mask",)
        if self.sequence("4885c9"):
            self.trap("0f84")
            self.expect("4883f9ff 7513 48ba0000000000000080 4839d0")
            self.trap("0f84")
            self.expect("4899 48f7f9")
            return ("rem",) if self.sequence("4889d0") else ("quot",)
        if self.sequence("4883f940"):
            self.trap("0f83")
            if self.sequence("48d3f8"):
                return ("shr",)
            self.trap("4889c2 48d3e0 4889c6 48d3fe 4839d6 0f85")
            return ("shl",)
        if self.sequence("89c2"):
            self.trap("4839d0 0f85")
            self.trap("594881f9011e0000 0f83")
            self.expect("4189840f98021000")
            return "record", 4
        if self.sequence("594881f9fd1d0000"):
            self.trap("0f83")
            self.expect("4989840f98021000")
            return "record", 8
        if self.sequence("4158595a5e5f"):
            self.trap("41ff5718 4885c0 0f88")
            return ("output",)
        if self.sequence("4981f8041e0000"):
            self.trap("0f83")
            self.trap("483dff000000 0f87")
            self.expect("4388840798021000 49ffc0")
            return ("append",)
        return self.x_loop()

    def x_loop(self):
        if self.sequence("483d000001000f9cc00fb6c0"):
            return "test", "<", 65536
        if self.sequence("49ffc1"):
            self.trap("0f80")
            return "inc", 1
        if self.sequence("49ffc0"):
            self.trap("0f80")
            return "inc", 0
        for pattern, slot, op, n in (("4983fa000f8f", 2, ">", 0), ("4983f8100f8c", 0, "<", 16)):
            if self.sequence(pattern):
                return "repeat", self.target(), slot, op, n
        if self.data.startswith(bytes.fromhex("483d"), self.pos) and self.data[self.pos+6:self.pos+8] == b"\x0f\x83":
            self.expect("483d")
            count = self.number(4)
            self.trap("0f83")
            self.expect("488d0d")
            base = self.target()
            self.expect("488b04c1")
            return self.table(base, count)
        return super().intel_task()

    def arm_drawing(self):
        if self.sequence("0000018a"):
            return ("mask",)
        if self.sequence("410000b5"):
            self.trap("")
            self.trap("0200f0d2 1f0002eb 200841ba 41000054")
            if self.sequence("000cc19a"):
                return ("quot",)
            self.expect("020cc19a 4080019b")
            return ("rem",)
        if self.sequence("3f0001f1"):
            self.trap("43000054")
            if self.sequence("0028c19a"):
                return ("shr",)
            self.trap("0220c19a 4328c19a 7f0000eb e00302aa 40000054")
            return ("shl",)
        if self.sequence("1f4020eb"):
            self.trap("40000054")
            self.expect("818740f8 025380d2 0202a0f2 4203028b")
            self.trap("23c083d2 3f0003eb 43000054")
            self.expect("406821b8")
            return "record", 4
        if self.sequence("818740f8 025380d2 0202a0f2 4203028b"):
            self.trap("a3bf83d2 3f0003eb 43000054")
            self.expect("406821f8")
            return "record", 8
        if self.sequence("848740f8"):
            self.trap("838740f8 828740f8 818740f8 808740f8 500f40f9 00023fd6 4000f8b6")
            return ("output",)
        if self.sequence("83c083d2"):
            self.trap("3f0103eb 43000054")
            self.trap("025380d2 0202a0f2 4203028b 1ffc03f1 49000054")
            self.expect("40682938 29050091")
            return ("append",)
        return self.arm_loop()

    def arm_loop(self):
        if self.sequence("4a0500b1"):
            self.trap("47000054")
            return "inc", 1
        if self.sequence("290500b1"):
            self.trap("47000054")
            return "inc", 0
        for pattern, slot, op, n, cond in (("7f0100f1", 2, ">", 0, 12), ("3f4100f1", 0, "<", 16, 11)):
            if self.sequence(pattern):
                pc, inst = self.pos, self.number(4)
                require(inst & 0xff00001f == 0x54000000+cond, "bad loop branch")
                return "repeat", pc+4*signed(inst >> 5 & 0x7ffff, 19), slot, op, n
        if self.sequence("1f0001eb e0c79f9a"):
            return "test", "<=", None
        if int.from_bytes(self.data[self.pos:self.pos+4], "little") & 0xffe0001f == 0xd2800003:
            count = self.arm_const(3)
            self.trap("1f0003eb 43000054")
            pc, adr, add = self.pos, self.number(4), self.number(4)
            require(adr & 0x9f00001f == 0x10000002 and add & 0xffc003ff == 0x91400042,
                    "bad drawing table address")
            delta = (adr >> 5 & 0x7ffff)*4 + (adr >> 29 & 3)
            self.expect("407860f8")
            return self.table(pc+signed(delta, 21)+(add >> 10 & 4095)*4096, count)
        return super().arm_task()

    def operation(self):
        if self.registers:
            op = self.local()
            if op:
                return op
        return self.x_drawing() if self.x86 else self.arm_drawing()

    intel_task = arm_task = operation
