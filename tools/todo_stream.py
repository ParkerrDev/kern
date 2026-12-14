"""Decode the Todo stream ABI and check one iteration of the native event loop."""
from dataclasses import dataclass, replace

from .module_replay import require
from .program_logic import num
from .task_decode import TaskDecoder
from .task_execution import TaskExecution


@dataclass(frozen=True)
class Stream:
    draw: int
    reply: int
    dispatch: int
    main: int
    loop: int
    end: int


STREAMS = {
    "x86_64": Stream(0x4770, 0x50d2, 0x548a, 0x5839, 0x58a5, 0x59fe),
    "aarch64": Stream(0x6a5c, 0x781c, 0x7d54, 0x83fc, 0x84ac, 0x86ac),
}
EVENT = 80
INFO = 96


class StreamDecoder(TaskDecoder):
    def __init__(self, task, cpu):
        super().__init__(task, cpu)
        self.at = STREAMS[cpu]
        self.zero_args.update((self.region.end, self.at.draw, self.at.reply))

    def scalar(self):
        return super().intel_task() if self.x86 else super().arm_task()

    def transfer(self, base):
        # fd was pushed separately. Keep the raw address inside this
        # operation, so a branch cannot skip the pointer calculation.
        push = self.layout.save
        require(self.eat(push), "missing buffer address")
        capacity = self.scalar()
        require(capacity[0] == "lit" and self.eat(push), "bad stream capacity")
        offset = self.scalar()
        require(offset == ("lit", 0) and self.eat(push), "bad stream offset")
        length = self.scalar()
        require(length[0] in ("lit", "get", "load"), "unknown stream length")
        factor = 1
        if length[0] != "lit":
            if self.x86:
                scale = self.scalar()
                require(scale[:2] == ("math", "*") and isinstance(scale[2], int), "bad row stride")
                factor = scale[2]
            else:
                require(self.eat(push), "missing row count")
                stride = self.scalar()
                require(stride[0] == "lit" and self.eat(self.layout.swap) and
                        self.scalar() == ("math", "*", None), "bad row stride")
                factor = stride[1]
        require(self.eat(push), "missing stream length")
        if self.x86:
            self.expect("4158 59 5a 5e 5f 41ff57")
            slot = self.number(1)
            self.trap("4885c0 0f88")
        else:
            self.expect("848740f8 838740f8 828740f8 818740f8 808740f8")
            slot = 16 if self.sequence("500b40f9") else 24
            if slot == 24:
                self.expect("500f40f9")
            self.trap("00023fd6 4000f8b6")
        require(slot in (16, 24), "wrong stream callback")
        return "receive" if slot == 16 else "send", base, capacity[1], length, factor

    def operation(self):
        op = self.scalar()
        if op[0] == "base":
            return self.transfer(op[1])
        if op == ("jump", self.at.loop) and self.pos > self.at.loop:
            return ("repeat",)
        return op

    intel_task = arm_task = operation


def signed32(t, value):
    return t("and", t("<=", num(-2147483648), value), t("<=", value, "2147483647"))


class StreamExecution(TaskExecution):
    decoder_type = StreamDecoder

    def __init__(self, task, model, arity):
        super().__init__(task, model, arity)
        self.at = self.decoder.at
        require(self.entry == self.at.main and self.at.end <= len(task)-8, "wrong stream entry")

    def returns(self, expected):
        t = self.t
        return t("and", t("or", *(path for path, _ in self.finished)),
                 *(t("=>", path, t("=", result, expected)) for path, result in self.finished))

    def transfer(self, s, op):
        # At most five simultaneous pushes, including the fd already on stack.
        # On x86 the call pushes its return address after popping all five.
        self.reserve(32)
        kind, base, capacity, source, factor = op
        require(len(s.stack) == 1 and EVENT <= base and 0 <= capacity <= self.storage-base,
                "bad callback frame or allocation")
        if source[0] == "get":
            require(source[1] in self.globals, "unknown stream count")
            count = self.globals[source[1]]
        else:
            count = num(source[1]) if source[0] == "lit" else s.read(source, ())
        length = self.t("*", count, num(factor))
        self.q.obligation(s.path, self.t("and", self.bounds(length, num(capacity)),
                          self.t("=", s.stack[0], "1" if kind == "send" else "0")))
        return length

    def cases(self, domain, witnesses):
        scripts = {"domain-"+name: self.q.script("false", self.t("and", domain, predicate))
                   for name, predicate in witnesses.items()}
        scripts["safety"] = self.q.script(self.t("and", *self.q.safety), domain)
        return scripts


class Framing(StreamExecution):
    """Cut the single back edge at the load of the freshly stored read result."""

    def __init__(self, task, model, dispatch, first):
        super().__init__(task, model, 7)
        self.first = first
        self.size, self.status, self.following, *self.words = self.q.names
        require(dispatch["entry"] == self.at.dispatch, "wrong dispatch entry")
        self.stack = dispatch["stack_bytes"]
        self.reads, self.calls = [], []
        self.code = self.iteration()

    def iteration(self):
        ops = self.decoder.block(self.entry, self.at.end, 2)
        pcs, values = list(ops), list(ops.values())
        read = [("lit", 0), ("save",), ("receive", EVENT, 16, ("lit", 16), 1), ("store", 0)]
        require(values[:4] == read and values.count(("repeat",)) == 1 and
                ops.get(self.at.loop) == ("load", 0), "bad initial read or loop")
        end = values.index(("repeat",))
        require(values[end-4:end] == read and pcs[4] < self.at.loop < pcs[end-4],
                "wrong continuation read")
        # The only way to continue is to complete the entire new read.
        # A successful back edge returns the next count to this proof cut.
        interior = set(pcs[1:4] + pcs[end-3:end+1])
        for op in values:
            if op[0] in ("branch", "jump"):
                require(op[1] not in interior, "branch inside read")
        ops[pcs[end]] = ("return",)
        if not self.first:
            # Start the next iteration with a fresh read and no other
            # initialized locals. The initial empty-input test is skipped.
            return {pc: op for pc, op in ops.items() if pc in pcs[:4] or pc >= self.at.loop}
        return ops

    def step(self, s, op, args):
        if op[0] == "receive":
            length = self.transfer(s, op)
            self.q.obligation(s.path, self.t("=", length, "16"))
            self.reads.append(s.path)
            return replace(s, stack=(), a=self.size if len(self.reads) == 1 else self.following)
        if op[0] == "field_i32":
            require(op[1] in range(EVENT, INFO, 4) and op[2:] == (16, 1, 4)
                    and len(self.reads) == 1 and not self.calls, "bad event word")
            self.q.obligation(s.path, self.t("and", self.t("=", s.a, "0"),
                              self.t("=", self.size, "16")))
            return replace(s, a=self.words[(op[1]-EVENT)//4])
        return super().step(s, op, args)

    def call(self, s, pc, op, nested):
        require(op == ("call", self.at.dispatch, 4) and len(s.stack) == 4 and len(self.reads) == 1,
                "unexpected stream call")
        self.reserve(self.stack)
        self.calls.append((s.path, s.stack))
        return replace(s, stack=(), a=self.status)

    def queries(self):
        q, t = self.q, self.t
        n, status = self.size, self.status
        domain = t("and", self.bounds(n, "16"), self.bounds(self.following, "16"),
                   *(signed32(t, word) for word in self.words))
        full, empty = t("=", n, "16"), t("=", n, "0")
        more = t("and", full, t("=", status, "0"))
        self.run(self.code, (), "true", 2, 0)
        require(len(self.reads) == 2 and len(self.calls) == 1, "wrong read or call count")
        active, args = self.calls[0]
        bad = "64" if self.first else t("ite", empty, "0", "64")
        result = t("ite", more, self.following, t("ite", full, status, bad))
        same = [t("=", a, b) for a, b in zip(args, self.words, strict=True)]
        q.lines.append(f"(define-fun answer () Int {status})")
        scripts = self.cases(domain, {"empty": empty, "short": t("=", n, "15"), "more": more,
                                     "stop": t("and", full, t("distinct", status, "0"))})
        scripts["framing"] = q.script(t("and", self.reads[0], t("=", more, self.reads[1]),
                                     t("=", active, full), t("=>", full, t("and", *same)),
                                     self.returns(result)), domain)
        return scripts


def verify(task, model, dispatch, output=None):
    first = Framing(task, model, dispatch, True)
    later = Framing(task, model, dispatch, False)
    start, tail = first.verify("first", output), later.verify("later", output)
    return dict(entry=first.entry, loop=first.at.loop, end=first.at.end,
                safety_checks=start["safety_checks"]+tail["safety_checks"],
                stack_bytes=max(first.peak, later.peak), queries={**start["queries"], **tail["queries"]})
