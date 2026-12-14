"""Independent event acceptance rules and byte layout for the Todo task."""
from dataclasses import replace

from .module_replay import require
from .program_logic import num
from .todo_clock import NOW, BUSY, STEP
from .todo_edits import BAR, GLOBALS, CAPACITY, EXTENT, ROWS
from .todo_pointer import FRAME, HELD, HOVER, KEYBOARD
from .todo_stream import INFO, StreamExecution, signed32
from .todo_update import UPDATE


class Output(StreamExecution):
    def __init__(self, task, model, arity):
        super().__init__(task, model, arity)
        require(BUSY+8 <= self.storage and ROWS+EXTENT <= self.storage, "short stream arena")
        self.stores, self.sends = [], []

    def step(self, s, op, args):
        t = self.t
        if op[0] in ("write_i32", "write"):
            require(op[1] in range(INFO, ROWS, 4) and op[2:] == (56, 1, 4)
                    and len(s.stack) == 1, "bad Info store")
            fits = signed32(t, s.a) if op[0] == "write_i32" else self.bounds(s.a, "4294967295")
            self.q.obligation(s.path, t("and", t("=", s.stack[0], "0"), fits))
            self.stores.append((op[1], s.path, s.a))
            return replace(s, stack=())
        if op[0] == "send":
            length = self.transfer(s, op)
            self.sends.append((op[1], op[2], s.path, length))
            return replace(s, stack=(), a=length)
        return super().step(s, op, args)

    def stores_match(self, active, expected):
        require([offset for offset, _, _ in self.stores] == list(expected), "wrong Info fields")
        t = self.t
        return t("and", *(t("and", t("=", active, path), t("=>", path, t("=", value, expected[k])))
                          for k, path, value in self.stores))

    def sends_match(self, expected):
        t, checks = self.t, []
        require(len(expected) == len(self.sends), "wrong number of stream writes")
        for actual, wanted in zip(self.sends, expected, strict=True):
            base, capacity, path, length = actual
            start, size, active, count = wanted
            require((base, capacity) == (start, size), "wrong output buffer")
            checks.extend((t("=", path, active), t("=>", active, t("=", length, count))))
        return t("and", *checks)


class Reply(Output):
    # Snapshot fields in protocol order, followed by the motion predicate inputs.
    fields = (*GLOBALS[:6], HELD, HOVER, *BAR[:2], KEYBOARD, BAR[2], FRAME, NOW, BUSY)

    def __init__(self, task, model, clock):
        super().__init__(task, model, len(self.fields))
        self.globals = dict(zip(self.fields, self.q.names, strict=True))
        require(self.r.end == clock["moving_entry"] and self.at.reply == UPDATE[model.cpu][1],
                "wrong reply or motion entry")
        self.moving = self.decoder.block(self.r.end, STEP[model.cpu][0], 0)
        self.code = self.decoder.block(self.at.reply, self.at.dispatch, 1)

    def step(self, s, op, args):
        if op[0] in ("write_i32", "write"):
            require(not self.sends, "late Info write")
        return super().step(s, op, args)

    def call(self, s, pc, op, nested):
        require(not nested and op == ("call", self.r.end, 0), "unexpected reply call")
        result = self.run(self.moving, (), s.path, 0, self.depth)
        return replace(s, a=result)

    def queries(self):
        t, q = self.t, self.q
        n, _, serial, _, _, _, _, _, pos, velocity, keyboard, goal, frame, now, busy = q.names
        # Every signed field may range over i32, independently of all others.
        # The two untouched words are result and carry, already in the buffer.
        domain = t("and", self.bounds(n, num(CAPACITY)), self.bounds(serial, "4294967295"),
                   *(signed32(t, v) for v in q.names[1:11] if v != serial))
        active = t("or", t("distinct", pos, goal), t("distinct", velocity, "0"),
                   t("<", frame, "15"), t("<", now, busy))
        header = dict(zip(range(INFO, 136, 4), q.names[:10], strict=True))
        header.update({136: t("bit", active), 148: keyboard})
        self.run(self.code, (), "true", 1, 0)
        q.lines.append(f"(define-fun answer () Int {n})")
        scripts = self.cases(domain, {"empty": t("=", n, "0"), "limit": t("=", n, "12"),
                                     "clipped": t("=", n, "13"), "full": t("=", n, "65536"),
                                     "unsigned": t("=", serial, "4294967295")})
        scripts["header"] = q.script(self.stores_match("true", header), domain)
        size = t("*", "16", t("imin", n, "12"))
        sends = [(INFO, 56, "true", "56"), (ROWS, EXTENT, t(">", n, "0"), size)]
        scripts["output"] = q.script(t("and", self.sends_match(sends), self.returns("0")), domain)
        return scripts


class Dispatch(Output):
    def __init__(self, task, model, update, reply, canvas):
        super().__init__(task, model, 9)
        self.words = self.q.names[:4]
        self.count, self.now, self.status, self.response, self.draw = self.q.names[4:]
        self.globals = {GLOBALS[0]: self.count, NOW: self.now}
        self.update = UPDATE[model.cpu][0]
        require(self.update == update["entry"] and update["end"] == reply["entry"] == self.at.reply
                and reply["end"] == self.at.dispatch, "wrong dispatch callees")
        require(canvas["entry"] == self.at.draw and canvas["end"] == self.update, "wrong drawing range")
        self.stacks = {self.update: update["stack_bytes"], self.at.reply: reply["stack_bytes"],
                       self.at.draw: canvas["stack_bytes"]}
        self.code = self.decoder.block(self.at.dispatch, self.entry, 1)
        self.calls = {}
        self.next = dict(zip(self.code, list(self.code.values())[1:]))

    def step(self, s, op, args):
        # Once update has ownership, only its status is available to the caller.
        if self.update in self.calls:
            require(op[0] in ("store", "load", "test", "lit", "save", "swap"), "late arena access")
        if op[0] == "send":
            require(not self.stores, "row dump after Info writes")
        return super().step(s, op, args)

    def call(self, s, pc, op, nested):
        _, target, argc = op
        require(target not in self.calls and len(s.stack) == argc, "bad dispatch call")
        if target == self.update:
            require(argc == 4 and len(self.stores) == 2 and self.at.reply not in self.calls,
                    "incomplete update arguments or defaults")
            result = self.status
        else:
            require(argc == 0 and target in (self.at.draw, self.at.reply), "unknown dispatch call")
            require(self.next.get(pc) == ("return",), "expected final draw or reply call")
            result = self.draw if target == self.at.draw else self.response
        self.reserve(self.stacks[target])
        self.calls[target] = s.path, s.stack
        return replace(s, a=result, stack=())

    def accepted(self):
        t, bound = self.t, self.bounds
        op, x, y, animate = self.words
        ready = t("ite", t("=", op, "0"), bound(x, "1"), t("distinct", self.now, "0"), boolean=True)
        return t("and", bound(op, "11"), bound(animate, "1"), ready,
                 t("=>", t("=", op, "5"), bound(t("mag", x), "3000000")),
                 t("=>", t("=", op, "6"), bound(t("mag", x), "1")),
                 t("=>", t("=", op, "7"), t("and", bound(x, "1000000"), bound(y, "999999"))))

    def queries(self):
        q, t = self.q, self.t
        op, x, _, _ = self.words
        domain = t("and", *(signed32(t, v) for v in self.words),
                   t("=>", t("distinct", self.now, "0"), self.bounds(self.count, num(CAPACITY))))
        ok = self.accepted()
        update = t("and", ok, t("<", op, "10"))
        draw = t("and", ok, t("=", op, "10"))
        dump = t("and", ok, t("=", op, "11"))
        success = t("=", self.status, "0")
        self.run(self.code, self.words, "true", 1, 0)
        require(set(self.calls) == {self.update, self.at.draw, self.at.reply}, "missing dispatch call")
        path, args = self.calls[self.update]
        same = [t("=", a, b) for a, b in zip(args, self.words, strict=True)]
        routes = t("and", t("=", path, update), t("=>", path, t("and", *same)),
                   t("=", self.calls[self.at.draw][0], draw),
                   t("=", self.calls[self.at.reply][0], t("and", update, success)))
        answer = t("ite", update, t("ite", success, self.response, self.status),
                   t("ite", draw, self.draw, t("ite", dump, "0", "64")))
        q.lines.append(f"(define-fun answer () Int {answer})")
        scripts = self.cases(domain, {
            "uninitialized": t("and", t("=", self.now, "0"), t("=", op, "1"), t("not", ok)),
            "reset": t("and", t("=", self.now, "0"), t("=", op, "0"), ok),
            "wheel": t("and", update, t("=", op, "5"), t("=", x, num(-3000000))),
            "error": t("and", update, t("not", success)), "draw": draw,
            "empty": t("and", dump, t("=", self.count, "0")),
            "full": t("and", dump, t("=", self.count, "65536"))})
        scripts["routing"] = q.script(t("and", routes, self.returns(answer)), domain)
        defaults = self.stores_match(update, {144: "0", 140: num(-1)})
        send = t("and", dump, t(">", self.count, "0"))
        rows = self.sends_match([(ROWS, EXTENT, send, t("*", self.count, "16"))])
        scripts["effects"] = q.script(t("and", defaults, rows), domain)
        return scripts


def verify_reply(task, model, clock, output=None):
    reply = Reply(task, model, clock)
    return dict(entry=reply.at.reply, end=reply.at.dispatch, **reply.verify("reply", output))


def verify_dispatch(task, model, update, reply, canvas, output=None):
    dispatch = Dispatch(task, model, update, reply, canvas)
    return dict(entry=dispatch.at.dispatch, end=dispatch.entry, draw_entry=dispatch.at.draw,
                **dispatch.verify("dispatch", output))
