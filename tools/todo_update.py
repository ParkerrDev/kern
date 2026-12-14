"""Check native input routing and keyboard navigation up to each verified call."""
from dataclasses import replace

from .module_replay import require
from .program_logic import num
from .task_decode import TaskDecoder
from .task_execution import TaskExecution
from .todo_pointer import FIELDS, OFFSET, MISS, hit

# Only the initialization and clock arms are omitted. Reaching either one
# is a failed safety condition for every event covered by this replay.
UPDATE = {
    "x86_64": (0x4cf5, 0x50d2, ((0x4d13, 0x4d29), (0x4ec8, 0x5000))),
    "aarch64": (0x71d8, 0x781c, ((0x7218, 0x723c), (0x752c, 0x76c8))),
}


class UpdateDecoder(TaskDecoder):
    # After the clock arm, calls save two scratch registers in the two
    # local slots. None of the checked paths reads a local. Require the
    # complete save/call/restore sequence and the matching stack cleanup.
    def intel_task(self):
        if not self.sequence("4c8945f8 4c894df0 e8"):
            return super().intel_task()
        target = self.target(True)
        self.expect("4c8b45f8 4c8b4df0 4881c4")
        size = self.number(4)
        require(size % 8 == 0, "bad saved call cleanup")
        return "saved_call", target, size // 8

    def arm_task(self):
        if not self.sequence("a9831ff8 aa031ff8"):
            return super().arm_task()
        target = self.target(True)
        self.expect("a9835ff8 aa035ff8")
        adjust = self.number(4)
        require(adjust & 0xffc01fff == 0x9100039c, "bad saved call cleanup")
        return "saved_call", target, (adjust >> 13) & 511


class Update(TaskExecution):
    decoder_type = UpdateDecoder

    def __init__(self, task, model, edit, pointer):
        super().__init__(task, model, 16)
        d, r = self.decoder, self.r
        self.start, self.end, self.omitted = UPDATE[model.cpu]
        require(self.end <= self.entry and r.pointer == pointer["pointer_entry"] and
                r.activate == edit["activate_entry"], "wrong event entry")
        self.cancel = d.block(r.cancel, r.pointer, 0)
        self.update = d.block(self.start, self.end, 2, omitted=self.omitted)
        self.next = dict(zip(self.update, list(self.update.values())[1:]))
        self.stacks = {r.pointer: pointer["stack_bytes"], r.activate: edit["stack_bytes"]}
        self.globals = dict(zip(FIELDS, self.q.names[:12], strict=True))
        self.writable = set(FIELDS[3:]) | {OFFSET}
        self.op, self.x, self.y, self.animate = self.q.names[12:]
        self.paths = []
        self.results = []

    def step(self, s, op, args):
        if op[0] == "write_i32":
            require(op == ("write_i32", 140, 56, 1, 4) and s.stack, "bad Info.result store")
            t = self.t
            self.q.obligation(s.path, t("and", t("=", s.stack[-1], "0"),
                              t("<=", num(-2147483648), s.a), t("<=", s.a, "2147483647")))
            self.results.append((s.path, s.a))
            return replace(s, stack=s.stack[:-1])
        require(op[0] not in ("load", "store") and
                not any(isinstance(x, tuple) and x[0] == "load" for x in op), "unexpected local")
        return super().step(s, op, args)

    def call(self, s, pc, op, nested):
        kind, target, n = op
        require(not nested and n <= len(s.stack), "bad event call")
        cut = len(s.stack) - n
        args = s.stack[cut:]
        if target in self.stacks:
            # Each transfer is immediately followed by the procedure exit.
            # The checked callee owns every subsequent arena change.
            require(not cut and self.next.get(pc) == ("return",), "expected final event call")
            self.reserve(self.stacks[target])
            self.paths.append((s.path, target, args))
            result = "0"
        elif target == self.r.cancel:
            require(n == 0 and kind == "call", "unexpected cancellation arguments")
            result = self.run(self.cancel, (), s.path, 0, self.depth)
        else:
            result = self.pure(target, args, s.path)
        return replace(s, a=result, b=None, stack=s.stack[:cut])

    def inputs(self):
        n, offset, mode, focus, keyboard, _, _, hover = self.q.names[:8]
        t, bound, op, x = self.t, self.bounds, self.op, self.x
        self.last = t("+", t("*", "2", n), "1")
        self.limit = t("imax", "0", t("-", t("*", "40", n), "153"))
        return t("and", bound(n, "65536"), bound(offset, self.limit), bound(mode, "1"),
                 t("<=", MISS, focus), t("<=", focus, self.last), bound(keyboard, "1"),
                 bound(hover, "1"), bound(self.animate, "1"), t("<=", "1", op),
                 t("<=", op, "9"), t("distinct", op, "7"),
                 t("=>", t("=", op, "5"), t("and", t("<=", num(-3000000), x), t("<=", x, "3000000"))),
                 t("=>", t("=", op, "6"), t("and", t("<=", MISS, x), t("<=", x, "1"))))

    def navigation(self):
        t, op, x = self.t, self.op, self.x
        n, offset, _, focus, keyboard, held, key, hover, pressed, size, origin, frame = self.q.names[:12]
        keys = t("=", op, "6")
        wheel = t("=", op, "5")
        cancel = t("or", keys, wheel, t("=", op, "4"))
        move = t("and", keys, t("distinct", x, "0"))
        forward = t("ite", t("=", focus, self.last), "0", t("+", focus, "1"))
        back = t("ite", t("<=", focus, "0"), self.last, t("-", focus, "1"))
        dest = t("ite", t("=", x, "1"), forward, back)
        top = t("*", "40", t("div", dest, "2"))
        visible = t("imin", top, t("imax", offset, t("-", top, "113")))
        scroll = t("imin", self.limit, t("imax", "0", t("+", offset, x)))
        reveal = t("and", move, t("<", dest, t("*", "2", n)))
        expected = (t("ite", wheel, scroll, t("ite", reveal, visible, offset)),
                    t("ite", move, dest, focus), t("ite", keys, "1", keyboard),
                    t("ite", cancel, MISS, held), key, t("ite", cancel, "0", hover),
                    t("ite", cancel, MISS, pressed), t("ite", cancel, "0", size),
                    origin, t("ite", cancel, "15", frame))
        fields = (OFFSET, *FIELDS[3:])
        return t("and", *(t("=", self.globals[k], v) for k, v in zip(fields, expected, strict=True)))

    def routing(self):
        t, op, x = self.t, self.op, self.x
        n, offset, _, focus = self.q.names[:4]
        event = self.q.names[12:]
        require(len(self.paths) == 3 and len(self.results) == 1, "missing event paths")
        direct = t("=", op, "9")
        enter = t("and", t("=", op, "6"), t("=", x, "0"))
        expected = [(t("<=", op, "3"), self.r.pointer, event),
                    (enter, self.r.activate, (focus, self.animate)),
                    (direct, self.r.activate, (x, self.animate))]
        checks = []
        for (path, target, args), (active, entry, values) in zip(self.paths, expected, strict=True):
            require(entry == target and len(args) == len(values), "bad event destination")
            checks.append(t("=", path, active))
            checks.extend(t("=>", active, t("=", a, b)) for a, b in zip(args, values, strict=True))
        path, result = self.results[0]
        checks.extend([t("=", path, t("=", op, "8")),
                       t("=>", path, t("=", result, hit(t, n, offset, x, self.y))),
                       t("or", *(p for p, _ in self.finished))])
        checks.extend(t("=>", p, t("=", a, "0")) for p, a in self.finished)
        return t("and", *checks)

    def queries(self):
        q, t = self.q, self.t
        domain = self.inputs()
        cases = {name: t("=", self.op, str(i)) for i, name in enumerate(
                 ("press", "drag", "release", "cancel", "wheel", "keys", "", "hit", "direct"), 1) if name}
        keys = cases.pop("keys")
        for x, name in enumerate(("back", "enter", "forward"), -1):
            cases[name] = t("and", keys, t("=", self.x, num(x)))
        scripts = {"domain-"+name: q.script("false", t("and", domain, pred))
                   for name, pred in cases.items()}
        self.run(self.update, q.names[12:], "true", 2, 0)
        q.lines.append(f"(define-fun answer () Int {self.globals[OFFSET]})")
        scripts["safety"] = q.script(t("and", *q.safety), domain)
        scripts["routing"] = q.script(self.routing(), domain)
        scripts["navigation"] = q.script(self.navigation(), domain)
        return scripts


def verify(task, model, edit, pointer, output=None):
    update = Update(task, model, edit, pointer)
    checks = update.verify("update", output)
    return dict(entry=update.start, end=update.end, omitted=[list(v) for v in update.omitted], **checks)
