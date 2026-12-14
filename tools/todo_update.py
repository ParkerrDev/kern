"""Check native input routing and keyboard navigation up to each verified call."""
from dataclasses import replace

from .module_replay import require, signed
from .program_decode import signed as extend
from .program_logic import num
from .task_decode import TaskDecoder
from .task_execution import TaskExecution
from .todo_invariants import button
from .todo_clock import STEP
from .todo_pointer import FIELDS, OFFSET, MISS, HOVER, SIZE, ORIGIN, FRAME, hit
from .todo_reset import INITIALIZE

UPDATE = {"x86_64": (0x4cf5, 0x50d2), "aarch64": (0x71d8, 0x781c)}


class UpdateDecoder(TaskDecoder):
    def saved(self):
        # Spill elapsed and remaining to the two reserved frame slots.
        target = self.target(True)
        self.expect("4c8b45f8 4c8b4df0" if self.x86 else "a9835ff8 aa035ff8")
        return target

    def intel_task(self):
        if self.sequence("4989c0"):
            return self.clock()
        if self.sequence("480385"):
            source = self.memory(extend(self.number(4), 32), False)
            self.trap("0f80")
            return "math", "+", source
        if not self.sequence("4c8945f8 4c894df0 e8"):
            return super().intel_task()
        target = self.saved()
        self.expect("4881c4")
        size = self.number(4)
        require(size % 8 == 0, "bad saved call cleanup")
        return "saved_call", target, size // 8

    def arm_task(self):
        if self.sequence("e90300aa"):
            return self.clock()
        if not self.sequence("a9831ff8 aa031ff8"):
            return super().arm_task()
        target = self.saved()
        adjust = self.number(4)
        require(adjust & 0xffc01fff == 0x9100039c, "bad saved call cleanup")
        return "saved_call", target, (adjust >> 13) & 511

    def divide(self, remainder):
        # Both divisions must use the saved elapsed value, including when
        # motion stops with unused whole ticks.
        if self.x86:
            self.expect("4c89c0 50")
            divisor = signed(self.x86_literal())
            self.trap("4889c1 58 4885c9 0f84")
            self.trap("4883f9ff 7513 48ba0000000000000080 4839d0 0f84")
            self.expect("4899 48f7f9")
            self.expect("4889d0" if remainder else "4989c1")
        else:
            self.expect("e00309aa 808f1ff8")
            divisor = signed(self.arm_literal(self.number(4)))
            self.trap("e10300aa 808740f8 410000b5")
            self.trap("0200f0d2 1f0002eb 200841ba 41000054")
            self.expect("020cc19a 4080019b" if remainder else "000cc19a ea0300aa")
        require(divisor > 0, "nonpositive clock divisor")
        return divisor

    def clock(self):
        # The only backward edge decrements a positive counter after one
        # successful tick. Both call sites restore both live registers.
        divisor = self.divide(False)
        loop = self.pos
        save = "4c8945f8 4c894df0 e8" if self.x86 else "a9831ff8 aa031ff8"
        if self.x86:
            self.expect("4c89c8 483d00000000 0f9fc0 0fb6c0 4885c0 0f84")
        else:
            self.expect("e0030aaa 808f1ff8 000080d2 e10300aa 808740f8 1f0001eb e0d79f9a 1f0000f1 41000054")
        done = self.target()
        self.expect(save)
        require(self.saved() == self.region.end, "wrong moving predicate")
        self.expect("483d00000000 0f95c0 0fb6c0" if self.x86 else
                    "808f1ff8 000080d2 e10300aa 808740f8 1f0001eb e0079f9a")
        require(self.pos == done, "bad exhausted clock branch")
        self.expect("4885c0 0f84" if self.x86 else "1f0000f1 41000054")
        exit_pc = self.target()
        self.expect(save)
        require(self.saved() == STEP[self.cpu][0], "wrong tick procedure")
        self.trap("4885c0 0f85" if self.x86 else "400000b4")
        self.trap("49ffc9 0f80" if self.x86 else "4a0500f1 47000054")
        if self.x86:
            self.expect("e9")
        require(self.target() == loop and self.pos == exit_pc, "wrong clock loop edge")
        self.expect("48c7c000000000 50" if self.x86 else "000080d2 808f1ff8")
        modulus = self.divide(True)
        self.expect("59" if self.x86 else "818740f8")
        field = self.x_field(True) if self.x86 else self.arm_field(True)
        require(field == ("write_i32", 144, 56, 1, 4), "wrong Info.carry store")
        return "advance", divisor, modulus, loop, exit_pc


class Update(TaskExecution):
    decoder_type = UpdateDecoder

    def __init__(self, task, model, edit, pointer, reset, clock):
        super().__init__(task, model, 16)
        d, r = self.decoder, self.r
        self.start, self.end = UPDATE[model.cpu]
        self.reset = INITIALIZE[model.cpu]
        require(self.end <= self.entry and r.pointer == pointer["pointer_entry"] and
                r.activate == edit["activate_entry"] and self.reset == reset["entry"] and
                r.end == clock["moving_entry"] and STEP[model.cpu][0] == clock["tick_entry"],
                "wrong event entry")
        self.cancel = d.block(r.cancel, r.pointer, 0)
        self.update = d.block(self.start, self.end, 2)
        self.next = dict(zip(self.update, list(self.update.values())[1:]))
        self.stacks = {r.pointer: pointer["stack_bytes"], r.activate: edit["stack_bytes"]}
        self.stacks[self.reset] = reset["stack_bytes"]
        self.clock_stack = clock["stack_bytes"]
        self.advance = None
        self.globals = dict(zip(FIELDS, self.q.names[:12], strict=True))
        self.writable = set(FIELDS[3:]) | {OFFSET}
        self.op, self.x, self.y, self.animate = self.q.names[12:]
        self.paths = []
        self.results = []

    def step(self, s, op, args):
        if op[0] == "advance":
            require(self.advance is None and len(args) == 4 and not s.stack, "bad clock call")
            self.reserve(max(16, self.clock_stack))
            t = self.t
            whole = t("quot", s.a, num(op[1]))
            carry = t("mod", s.a, num(op[2]))
            self.q.obligation(s.path, t("and", self.bounds(s.a, "60999999"),
                              self.bounds(whole, "60"), self.bounds(carry, "999999")))
            self.advance = s.path, whole, carry, op[3], op[4]
            return replace(s, a=carry, b=None)
        if self.advance and op[0] in ("get", "put") and op[1] in (SIZE, FRAME):
            # These are the only shared fields a tick can change. A later
            # operation must not reuse their pre-loop values on this path.
            self.q.obligation(s.path, self.t("not", self.advance[0]))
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
        state = t("and", bound(n, "65536"), bound(offset, self.limit), bound(mode, "1"),
                  t("<=", MISS, focus), t("<=", focus, self.last), bound(keyboard, "1"),
                  bound(hover, "1"))
        return t("and", bound(op, "9"), bound(self.animate, "1"),
                 t("ite", t("=", op, "0"), bound(x, "1"), state, boolean=True),
                 t("=>", t("=", op, "5"), t("and", t("<=", num(-3000000), x), t("<=", x, "3000000"))),
                 t("=>", t("=", op, "6"), t("and", t("<=", MISS, x), t("<=", x, "1"))),
                 t("=>", t("=", op, "7"), t("and", bound(x, "1000000"), bound(self.y, "999999"))))

    def time(self):
        require(self.advance is not None, "missing clock loop")
        active, whole, carry, _, _ = self.advance
        t = self.t
        # The unique quotient and remainder account for every microsecond
        # and the previous fraction once, even when the guard is false.
        total = t("+", t("*", "60", self.x), self.y)
        split = t("+", t("*", "1000000", whole), carry)
        return t("and", t("=", active, t("=", self.op, "7")),
                 t("=>", active, t("=", total, split)))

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
        require(len(self.paths) == 4 and len(self.results) == 1, "missing event paths")
        direct = t("=", op, "9")
        enter = t("and", t("=", op, "6"), t("=", x, "0"))
        expected = [(t("=", op, "0"), self.reset, (x,)),
                    (t("and", t(">", op, "0"), t("<=", op, "3")), self.r.pointer, event),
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
                 ("reset", "press", "drag", "release", "cancel", "wheel", "keys", "clock", "hit", "direct"))}
        cases["maximum"] = t("and", cases["clock"], t("=", self.x, "1000000"), t("=", self.y, "999999"))
        cases["fraction"] = t("and", cases["clock"], t("=", self.x, "1"), t("=", self.y, "999940"))
        keys = cases.pop("keys")
        for x, name in enumerate(("back", "enter", "forward"), -1):
            cases[name] = t("and", keys, t("=", self.x, num(x)))
        scripts = {"domain-"+name: q.script("false", t("and", domain, pred))
                   for name, pred in cases.items()}
        self.run(self.update, q.names[12:], "true", 2, 0)
        q.lines.append(f"(define-fun answer () Int {self.globals[OFFSET]})")
        scripts["safety"] = q.script(t("and", *q.safety), domain)
        scripts["time"] = q.script(self.time(), domain)
        scripts["routing"] = q.script(self.routing(), domain)
        scripts["navigation"] = q.script(self.navigation(), domain)
        before = button(t, q.names[7], *q.names[9:12])
        after = button(t, *(self.globals[k] for k in (HOVER, SIZE, ORIGIN, FRAME)))
        scripts["invariant"] = q.script(after, t("and", domain, before))
        return scripts


def verify(task, model, edit, pointer, reset, clock, output=None):
    update = Update(task, model, edit, pointer, reset, clock)
    checks = update.verify("update", output)
    return dict(entry=update.start, end=update.end, clock_loop=update.advance[3],
                clock_exit=update.advance[4], **checks)
