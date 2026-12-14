"""Propose a structured instruction trace and mathematical rule for Lean to check."""
import re

if __package__:
    from . import module_replay as word
else:
    import module_replay as word

require = word.require
COMPARE = {b"<": "lt", b"<=": "le", b">": "gt", b">=": "ge", b"==": "eq", b"!=": "ne"}
BINARY = {b"+": (1, "add"), b"-": (1, "sub"), b"*": (2, "mul")}


class Specification(word.Reader):
    def __init__(self, source):
        super().__init__(source)
        self.scope = self.names.copy()
        bindings = []
        if self.peek() == b"{":
            self.take()
            while self.peek() == b"let":
                self.take()
                name = self.take()
                require(re.fullmatch(word.IDENT, name) and name not in word.RESERVED
                        and name not in self.scope, "invalid local name")
                self.take(b"=")
                bindings.append((name, self.expression()))
                require(len(bindings) <= 64, "too many local names")
                self.scope.append(name)
                self.take(b";")
            require(bindings, "expected a local definition")
        self.ranged = self.peek() != b"out"
        if not self.ranged:
            self.take()
            self.take(b"==")
            self.rule = f"(.answer {self.expression()})"
        else:
            self.rule = self.ranges()
        if bindings:
            self.take(b"}")
        require(self.pos == len(self.source), "extra specification input")
        for name, value in reversed(bindings):
            self.rule = f"(.bind {list(name)} {value} {self.rule})"

    def ranges(self):
        pairs = []
        while True:
            low = self.expression()
            self.take(b"<=")
            self.take(b"out")
            self.take(b"<=")
            high = self.expression()
            pairs.append(f"({low}, {high})")
            require(len(pairs) <= 32, "too many output ranges")
            if self.peek() != b"&&":
                return "(.ranges [" + ", ".join(pairs) + "])"
            self.take()

    def peek(self):
        match = word.TOKEN.match(self.source, self.pos)
        return match[1] if match else None

    def expression(self, depth=1, priority=0):
        require(depth <= word.MAX_DEPTH, "specification too deep")
        left = self.atom(depth + 1)
        while self.peek() in BINARY:
            prec, op = BINARY[self.peek()]
            if prec < priority:
                break
            self.take()
            right = self.expression(depth + 1, prec + 1)
            left = f"(.{op} {left} {right})"
            depth += 1
            require(depth <= word.MAX_DEPTH, "specification too deep")
        return left

    def atom(self, depth):
        token = self.take()
        if token in self.scope:
            return f"(.var {self.scope.index(token)})"
        if token.isdigit():
            require(len(token) <= 19 and str(int(token)).encode() == token and
                    int(token) <= word.LIMIT, "expected a canonical i64 magnitude")
            return f"(.num {int(token)})"
        if token == b"-":
            return f"(.neg {self.expression(depth, 3)})"
        if token == b"(":
            value = self.expression(depth)
            self.take(b")")
            return f"(.group {value})"
        if token == b"if":
            left = self.expression(depth)
            rel = self.take()
            require(rel in COMPARE, "expected a comparison")
            right = self.expression(depth)
            self.take(b"{")
            yes = self.expression(depth)
            self.take(b"}")
            self.take(b"else")
            self.take(b"{")
            no = self.expression(depth)
            self.take(b"}")
            return f"(.choose .{COMPARE[rel]} {left} {right} {yes} {no})"
        if token in (b"min", b"max"):
            self.take(b"(")
            x = self.expression(depth)
            self.take(b",")
            y = self.expression(depth)
            self.take(b")")
            return f"(.{'min' if token == b'min' else 'max'} {x} {y})"
        require(token in (b"clamp", b"int"), "expected a signed integer expression")
        separator, op = (b",", "clamp") if token == b"clamp" else (b"<=", "between")
        self.take(b"(")
        x = self.expression(depth)
        self.take(separator)
        y = self.expression(depth)
        self.take(separator)
        z = self.expression(depth)
        self.take(b")")
        return f"(.{op} {x} {y} {z})"


def instructions(table):
    return {bytes.fromhex(k): "." + v for k, v in table.items()}


X86 = instructions({
    "595a4889c64839c8480f4ff1480f4cc14839d0480f4fc24839f0480f4cc6": "median",
    "4883f8017408b84300000041ffe7": "watch",
    "4889c8": "middle",
    "48f7d8": "neg", "4801c0": "twice", "48ffc0": "inc", "48ffc8": "dec",
    "4801c8": "add", "4829c8": "sub", "480fafc1": "mul",
    "4839c8480f4fc1": "min", "4839c8480f4cc1": "max",
    **{f"4839c80f9{cc}c00fb6c0": f"compare .{rel}"
       for cc, rel in zip("cefd45", COMPARE.values(), strict=True)}
})
ARM = instructions({
    "810bc1a81f0001eb03b0819a00a0819a1f0002eb00d0829a1f0003eb00a0839a": "median",
    "1f0400f160000054600880d260031fd6": "watch",
    "e00301aa": "middle",
    "e00300cb": "neg", "0000008b": "twice", "00040091": "inc", "000400d1": "dec",
    "0000018b": "add", "000001cb": "sub", "007c019b": "mul",
    "1f0001eb00d0819a": "min", "1f0001eb00a0819a": "max",
    **{f"1f0001ebe0{cc}79f9a": f"compare .{rel}"
       for cc, rel in zip("acdb10", COMPARE.values(), strict=True)}
})


class Decoder(word.Operands):
    def __init__(self, data, cpu, arity):
        super().__init__(data, cpu, arity)
        self.monitored = False
        self.x = self.layout is word.X86
        self.ops = X86 if self.x else ARM
        if self.x:
            require(self.eat(self.layout.enter[:-4]), "unsupported x86 frame")
            size = self.number(4)
            require(size % 8 == 0, "unaligned local storage")
            self.slots = size // 8
            self.conditional = bytes.fromhex("4885c00f84")
        else:
            require(self.eat(self.layout.enter[:8]), "unsupported ARM frame")
            inst = self.number(4)
            require(inst & 0xffe0001f == 0xd2800002, "expected a frame offset")
            self.slots = (inst >> 5) & 65535
            require(self.eat(self.layout.enter[-4:]), "expected frame adjustment")
            self.conditional = bytes.fromhex("1f0000f141000054")
        require(self.slots <= 64 and data.endswith(self.layout.leave), "unsupported frame or return")
        self.code, _ = self.block(len(data) - len(self.layout.leave), 0)

    def memory(self, displacement, store):
        require(displacement % 8 == 0, "unaligned slot")
        if displacement > 0:
            require(not store, "write to argument")
            return f".arg {self.load(displacement)}"
        index = -displacement // 8 - 1
        require(0 <= index < self.slots, "invalid local slot")
        return f".{'store' if store else 'load'} {index}"

    def vote(self, displacement):
        # A signature proposes the instruction count. Lean checks all
        # comparisons, destinations, repair stores and the failure exit.
        options = (("488b02488b4a084c8b42104839c8750b", 59, "three", 3),
                   ("488b02488b4a084c8b42104839c8750d", 73, "four", 4)) if self.x else (
                   ("400440a9430840f9", 56, "three", 3),
                   ("400440a9431041a9", 84, "four", 4))
        for signature, size, kind, count in options:
            if self.data.startswith(bytes.fromhex(signature), self.pos):
                index = -displacement // 8 - 1
                require(displacement % 8 == 0 and count-1 <= index < self.slots,
                        "protected words outside frame")
                self.monitored = True
                self.pos += size
                return f".vote .{kind} {index}"
        raise ValueError("expected a three or four word vote")

    def op(self):
        if self.eat(self.layout.save):
            self.saves += 1
            return ".save"
        if self.eat(self.layout.swap):
            return ".swap"
        for encoding, op in self.ops.items():
            if self.eat(encoding):
                self.monitored |= op == ".watch"
                return op
        if self.x:
            if self.eat(bytes.fromhex("488d95")):
                return self.vote(self.number(4) - 2**32)
            store = self.eat(bytes.fromhex("488985"))
            if store or self.eat(bytes.fromhex("488b85")):
                offset = self.number(4)
                return self.memory(offset if offset < 2**31 else offset - 2**32, store)
            lit = self.x86_literal()
        else:
            inst = self.number(4)
            if inst & 0xffe0001f == 0xd2800002:
                return self.arm_memory(8 * ((inst >> 5) & 65535))
            lit = self.arm_literal(inst)
        return f".lit ({word.signed(lit)})"

    def arm_memory(self, offset):
        if self.eat(bytes.fromhex("a20f02cb")):
            offset = -offset
        else:
            require(self.eat(bytes.fromhex("a20f028b")), "expected frame address")
        store = self.eat(bytes.fromhex("400000f9"))
        if not store and not self.eat(bytes.fromhex("400040f9")):
            return self.vote(offset)
        return self.memory(offset, store)

    def jump(self):
        offset = self.number(4)
        if self.x:
            return self.pos + offset
        require(offset >> 25 == 10, "expected a forward B instruction")
        return self.pos - 4 + 4 * (offset & 0x1ffffff)

    def block(self, end, depth, allow_jump=False):
        require(depth <= word.MAX_DEPTH and self.pos <= end <= len(self.data), "invalid branch extent")
        steps, target = [], None
        while self.pos < end:
            if self.eat(self.conditional):
                boundary = self.jump()
                require(self.pos <= boundary <= end, "branch outside block")
                yes, join = self.block(boundary, depth + 1, True)
                no = ".done"
                if join is not None:
                    require(boundary < join <= end, "invalid branch join")
                    no, _ = self.block(join, depth + 1)
                steps.append(f".branch {yes} {no}")
            elif allow_jump and self.pos + (5 if self.x else 4) == end and (
                    self.eat(b"\xe9") if self.x else self.data[end-1] in (20, 21)):
                target = self.jump()
            else:
                steps.append(f".step ({self.op()})")
        require(self.pos == end, "instruction crosses branch boundary")
        return "".join(f"({item} " for item in steps) + ".done" + ")" * len(steps), target


def decode(data, names):
    cpu, budget = word.envelope(data, names)
    program = Decoder(data[32:-8], cpu, len(names))
    require(budget == 336 + 8 * (program.slots + program.saves), "unexpected stack budget")
    return cpu, program


def certificate(source, spec, modules, linux_bodies=None):
    lines = [
        "import ArithmeticStack", "open Kern.ArithmeticReplay", "open Kern.WordReplay (Bytes)",
        "set_option maxRecDepth 16384", "set_option maxHeartbeats 4000000",
        f"def source : Bytes := {list(source)}",
        f"def names : List Bytes := {[list(s) for s in spec.names]}",
        f"def rule : Rule := {spec.rule}",
        "attribute [local simp] rule runs pushes step write result eval fits meaningful defined",
        "theorem specification : describes source names rule = true := by decide +kernel",
    ]
    if any(program.monitored for _, _, program in modules):
        lines.append("attribute [local simp] replicated Kern.Monitor.read_iff Kern.Monitor.needed")
    if spec.ranged:
        lines.append("attribute [local simp] allowed Int.min_def Int.max_def")
    proofs = {}
    n = len(spec.names)
    for i, (image, cpu, program) in enumerate(modules):
        arch = ".x86" if cpu == "x86_64" else ".arm"
        key = (program.code, program.slots)
        if key not in proofs:
            proofs[key] = i
            lines += [
                f"def body{i} : Code := {program.code}",
                f"theorem correct{i} : Correct {n} {program.slots} body{i} rule := by",
                "  intro args a b domain ha hb",
                *(f"  have h{j} := domain {j} (by decide)" for j in range(n)),
                f"  simp [body{i}] at *",
                "  all_goals try simp [selectIf]",
                *(["  all_goals grind"] if spec.ranged else ["  all_goals repeat' split", "  all_goals omega"]),
            ]
        j = proofs[key]
        lines += [
            f"def image{i} : Bytes := {list(image)}",
            f"theorem checked{i} : Certified {arch} image{i} source names {program.slots} body{j} rule :=",
            f"  ⟨by decide +kernel, specification, correct{j}⟩",
            f"#print axioms checked{i}",
            f"theorem stack{i} : Slop.ArithmeticStack.Secured {arch} image{i} source names "
            f"{program.slots} body{j} rule :=",
            f"  Slop.ArithmeticStack.certifyStack checked{i} (by decide +kernel)",
            f"#print axioms stack{i}",
        ]
        if linux_bodies is not None:
            lines += [
                f"def linuxBody{i} : Bytes := {list(linux_bodies[i])}",
                f"theorem linux{i} : LinuxCertified {arch} image{i} linuxBody{i} source names "
                f"{program.slots} body{j} rule :=",
                f"  ⟨checked{i}, by decide +kernel⟩",
                f"#print axioms linux{i}",
                f"theorem linuxStack{i} : Slop.ArithmeticStack.LinuxSecured {arch} image{i} "
                f"linuxBody{i} source names {program.slots} body{j} rule :=",
                f"  ⟨linux{i}, stack{i}, by decide +kernel⟩",
                f"#print axioms linuxStack{i}",
            ]
    return "\n".join(lines) + "\n"
