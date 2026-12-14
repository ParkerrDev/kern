"""Replay initialization starting from arbitrary contents of a reused Todo arena."""
from dataclasses import replace

from .module_replay import require, signed
from .program_decode import signed as extend
from .program_logic import num
from .task_decode import TaskDecoder
from .task_execution import TaskExecution
from .todo_invariants import animation
from .todo_clock import ANIMATION
from .todo_edits import CAPACITY, EXITS, GLOBALS, ROWS

INITIALIZE = {"x86_64": 0x1fed, "aarch64": 0x2d98}
SCALARS = tuple(range(GLOBALS[0], GLOBALS[-1]+8, 8))
DEADLINE = ("write", EXITS+24, 32, 16, 8)
ID = ("write", ROWS, 16, CAPACITY, 4)
CHECKED = ("write", ROWS+4, 16, CAPACITY, 4)
BORN = ("write", ROWS+8, 16, CAPACITY, 8)


class ResetDecoder(TaskDecoder):
    def intel_task(self):
        if self.sequence("4989c0 e9"):
            return self.loop()
        return super().intel_task()

    def arm_task(self):
        if self.sequence("e90300aa"):
            return self.loop()
        return super().arm_task()

    def store(self):
        # The loop index lives in r8 or x9, disjoint from all temporaries
        # of a field access. Each store pushes and pops exactly one index.
        index = "4c89c0" if self.x86 else "e00309aa"
        self.expect(index)
        require(self.eat(self.layout.save), "missing reset index")
        value = None
        if not self.sequence(index):
            value = signed(self.x86_literal() if self.x86 else self.arm_literal(self.number(4)))
        self.expect("59" if self.x86 else "818740f8")
        field = self.x_field(True) if self.x86 else self.arm_field(True)
        return field, value

    def loop(self):
        test = self.target()
        body = self.pos
        stores = [self.store()]
        if stores[0][0] == ID:
            stores.extend((self.store(), self.store()))
        fields = tuple(field for field, _ in stores)
        require(fields in ((DEADLINE,), (ID, CHECKED, BORN)), "bad reset destinations")
        if self.x86:
            self.trap("49ffc0 0f80")
            require(self.pos == test, "bad x86 reset test")
            self.expect("4983f8")
            limit = extend(self.number(1), 8)
            if self.sequence("7c"):
                jump = extend(self.number(1), 8)
                dest = self.pos + jump
            else:
                self.expect("0f8c")
                dest = self.target()
        else:
            self.trap("290500b1 47000054")
            require(self.pos == test, "bad ARM reset test")
            cmp = self.number(4)
            require(cmp & 0xffc003ff == 0xf100013f, "bad ARM reset comparison")
            limit = (cmp >> 10) & 4095
            pc = self.pos
            jump = self.number(4)
            require(jump & 0xff00001f == 0x5400000b, "bad ARM reset condition")
            dest = pc + 4 * extend((jump >> 5) & 0x7ffff, 19)
        require(dest == body and limit == (16 if fields == (DEADLINE,) else 3),
                "wrong reset loop target or count")
        return "reset", limit, tuple(stores)


class Reset(TaskExecution):
    decoder_type = ResetDecoder

    def __init__(self, task, model):
        # Mode, all 22 live scalars, 16 exit deadlines and nine row fields.
        super().__init__(task, model, 1+len(SCALARS)+16+9)
        self.start = INITIALIZE[model.cpu]
        require(self.r.identity <= self.entry and SCALARS[-1]+8 <= self.storage,
                "short initialization code or arena")
        self.code = self.decoder.block(self.start, self.r.identity, 1)
        self.writable = set(SCALARS)
        self.globals = dict(zip(SCALARS, self.q.names[1:1+len(SCALARS)], strict=True))
        cells = [(DEADLINE, i) for i in range(16)]
        cells.extend((field, i) for i in range(3) for field in (ID, CHECKED, BORN))
        self.cells = dict(zip(cells, self.q.names[-25:], strict=True))

    def call(self, s, pc, op, nested):
        _, target, n = op
        require(0 < n <= len(s.stack), "bad initialization call")
        value = self.pure(target, s.stack[-n:], s.path)
        return replace(s, a=value, b=None, stack=s.stack[:-n])

    def store(self, s, field, i, value):
        if field[-1] == 4:
            self.q.obligation(s.path, self.bounds(value, "4294967295"))
        self.cells[field, i] = self.t("ite", s.path, value, self.cells[field, i])

    def step(self, s, op, args):
        if op[0] == "reset":
            # The initial jump goes to the signed comparison. Once we
            # prove a zero start, unit increments fit through the bound.
            self.q.obligation(s.path, self.t("=", s.a, "0"))
            for i in range(op[1]):
                for field, value in op[2]:
                    self.store(s, field, i, num(i if value is None else value))
            return replace(s, a=None, b=None)
        if op[0] == "write":
            require(op == CHECKED and s.stack, "bad initial checked field")
            self.q.obligation(s.path, self.t("=", s.stack[-1], "0"))
            self.store(s, CHECKED, 0, s.a)
            return replace(s, stack=s.stack[:-1])
        return super().step(s, op, args)

    def queries(self):
        q, t = self.q, self.t
        mode = q.names[0]
        domain = self.bounds(mode, "1")
        scripts = {"domain-"+name: q.script("false", t("and", domain, t("=", mode, num(i))))
                   for i, name in enumerate(("spring", "timed"))}
        self.run(self.code, [mode], "true", 1, 0)
        values = (3, 1, 3, mode, 0, -1, 0, -1, -1, 0, 104000, 0, 104000, 104000, 15,
                  -1, 0, 0, 15, 15, 0, 0)
        checks = [t("=", self.globals[k], num(v) if isinstance(v, int) else v)
                  for k, v in zip(SCALARS, values, strict=True)]
        for (field, i), value in self.cells.items():
            target = i if field == ID else int(field == CHECKED and i == 0)
            checks.append(t("=", value, num(target)))
        checks.append(t("or", *(p for p, _ in self.finished)))
        checks.extend(t("=>", p, t("=", a, "0")) for p, a in self.finished)
        q.lines.append(f"(define-fun answer () Int {self.globals[SCALARS[0]]})")
        scripts["safety"] = q.script(t("and", *q.safety), domain)
        scripts["reset"] = q.script(t("and", *checks), domain)
        scripts["invariant"] = q.script(animation(t, [self.globals[k] for k in ANIMATION]), domain)
        return scripts


def verify(task, model, output=None):
    reset = Reset(task, model)
    checks = reset.verify("reset", output)
    return dict(entry=reset.start, end=reset.r.identity, scalars=len(SCALARS),
                row_fields=9, deadlines=16, **checks)
