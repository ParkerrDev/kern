"""Check pointer capture in the native Todo task, including the call to activate."""
from dataclasses import replace

from .module_replay import require
from .program_logic import num
from .task_execution import TaskExecution
from .todo_invariants import button
from .todo_edits import ROWS, CAPACITY

COUNT, OFFSET, TIMED = 0x1020a0, 0x1020c0, 0x1020b8
FOCUS, KEYBOARD = 0x1020c8, 0x1020d0
HELD, KEY, HOVER = 0x1020d8, 0x1020e0, 0x1020e8
PRESSED, SIZE, ORIGIN, FRAME = 0x102118, 0x102120, 0x102128, 0x102130
FIELDS = (COUNT, OFFSET, TIMED, FOCUS, KEYBOARD, HELD, KEY, HOVER, PRESSED, SIZE, ORIGIN, FRAME)
MISS = num(-1)


def hit(t, n, offset, x, y):
    """Visible rectangle specification in window coordinates, with a clipped last row."""

    def inside(a, low, high):
        return t("and", t("<=", low, a), t("<", a, high))

    def button(left, right, top, height):
        return t("and", inside(x, str(left), str(right)), inside(y, top, t("+", top, str(height))))

    footer = t("*", "2", n)
    bar = t("imin", "201", t("imax", "52", t("+", "48", t("*", "40", n))))
    i = t("div", t("+", t("-", y, "40"), offset), "40")
    top = t("-", t("+", "50", t("*", "40", i)), offset)
    row = t("*", "2", i)
    visible = t("and", inside(y, "40", t("-", bar, "12")), t("<", i, n))
    controls = t("ite", button(36, 52, top, 16), row,
                 t("ite", button(278, 324, top, 15), t("+", row, "1"), MISS))
    return t("ite", button(24, 86, bar, 15), footer,
             t("ite", button(258, 336, bar, 15), t("+", footer, "1"),
               t("ite", visible, controls, MISS)))


class Pointer(TaskExecution):
    def __init__(self, task, model, edit):
        super().__init__(task, model, 18)
        d, r = self.decoder, self.r
        require(r.end <= self.entry and FRAME+8 <= self.storage, "short pointer code or arena")
        require(edit["activate_entry"] == r.activate and edit["end"] == r.highlight,
                "wrong verified edit entry")
        self.edit_stack = edit["stack_bytes"]
        self.helpers = {
            r.identity: (1, d.block(r.identity, r.retarget, 0)),
            r.highlight: (2, d.block(r.highlight, r.cancel, 0)),
            r.cancel: (0, d.block(r.cancel, r.pointer, 0)),
        }
        self.pointer = d.block(r.pointer, r.end, 2)
        self.globals = dict(zip(FIELDS, self.q.names[:12], strict=True))
        self.writable = set(FIELDS[3:])
        self.op, self.x, self.y, self.animate, self.row_key, self.after = self.q.names[12:]
        self.transfer = None
        self.slot = hit(self.t, *self.q.names[:2], self.x, self.y)

    def step(self, s, op, args):
        t = self.t
        if op[0] == "field":
            require(op == ("field", ROWS, 16, CAPACITY, 4) and self.transfer is None,
                    "expected an original row key")
            # A key can be substituted only for the actual visible row.
            self.q.obligation(s.path, t("and", t(">=", self.slot, "0"),
                t("=", s.a, t("div", self.slot, "2")), t("<", s.a, self.q.names[0])))
            return replace(s, a=self.row_key)
        if self.transfer is not None and op[0] == "get":
            require(op[1] not in (COUNT, OFFSET, TIMED), "read of an old edit field")
        return super().step(s, op, args)

    def call(self, s, pc, op, nested):
        _, target, n = op
        require(not nested and n <= len(s.stack), "bad pointer call")
        cut = len(s.stack) - n
        args = s.stack[cut:]
        if target == self.r.activate:
            require(self.transfer is None and n == 2, "unexpected activation")
            self.reserve(self.edit_stack)
            # Under the checked edit preconditions activation returns zero.
            # Treat its new focus as arbitrary. The caller must take the
            # value from memory even on a rejected insertion.
            self.transfer = (s.path, *args, self.globals[FOCUS], self.globals[KEYBOARD])
            self.globals[FOCUS] = self.t("ite", s.path, self.after, self.globals[FOCUS])
            result = "0"
        elif target in self.helpers:
            arity, code = self.helpers[target]
            require(n == arity, "wrong helper arity")
            result = self.run(code, args, s.path, 0, self.depth)
        else:
            result = self.pure(target, args, s.path)
        return replace(s, a=result, b=None, stack=s.stack[:cut])

    def inputs(self):
        t, bound = self.t, self.bounds
        n, y, mode, _, keyboard, _, _, hover = self.q.names[:8]
        return t("and", bound(n, "65536"), bound(y, t("imax", "0", t("-", t("*", "40", n), "153"))),
                 bound(mode, "1"), bound(keyboard, "1"), bound(hover, "1"),
                 t("<=", "1", self.op), t("<=", self.op, "3"), bound(self.animate, "1"),
                 bound(self.row_key, "4294967294"))

    def capture(self):
        t, slot = self.t, self.slot
        n, _, _, _, _, held, key = self.q.names[:7]
        footer = t("*", "2", n)
        current = t("ite", t("=", slot, MISS), MISS, t("ite", t("<", slot, footer), self.row_key,
                    t("ite", t("=", slot, footer), num(-2), num(-3))))
        same = t("and", self.bounds(held, "131073"), t(">=", slot, "0"),
                 t("=", key, current), t("=", t("mod", held, "2"), t("mod", slot, "2")))
        return current, same

    def result(self, current, same):
        t, slot = self.t, self.slot
        _, _, timed, focus, keyboard, held, key, hover, pressed, size, origin, frame = self.q.names[:12]
        down, drag, up = (t("=", self.op, str(i)) for i in (1, 2, 3))
        hit = t(">=", slot, "0")
        change = t("and", drag, t(">=", held, "0"), t("distinct", hover, t("bit", same)))
        refresh = t("or", down, change, up)
        lit = t("or", t("and", down, hit), t("and", change, same))
        keep = t("and", same, t("=", t("mod", slot, "2"), "0"))
        tween = t("and", t("=", timed, "1"), t("=", self.animate, "1"), t("or", t("not", up), keep))
        expected = (
            t("ite", up, self.after, t("ite", t("and", down, hit), slot, focus)),
            t("ite", down, "0", keyboard),
            t("ite", down, slot, t("ite", up, MISS, held)),
            t("ite", down, current, key),
            t("ite", refresh, t("bit", lit), hover),
            t("ite", up, t("ite", keep, self.after, MISS), t("ite", lit, slot, pressed)),
            t("ite", t("and", refresh, t("not", tween)), t("ite", lit, "10000", "0"), size),
            t("ite", refresh, size, origin),
            t("ite", refresh, t("ite", tween, "0", "15"), frame))
        checks = [t("=", self.globals[k], v) for k, v in zip(FIELDS[3:], expected, strict=True)]
        require(self.transfer and self.finished, "missing pointer activation or return")
        path, dest, animate, old_focus, old_keyboard = self.transfer
        checks.extend([t("=", path, up), t("=>", up, t("and",
                       t("=", dest, t("ite", same, slot, MISS)), t("=", animate, self.animate),
                       t("=", old_focus, focus), t("=", old_keyboard, keyboard))),
                       t("or", *(p for p, _ in self.finished))])
        checks.extend(t("=>", p, t("=", a, "0")) for p, a in self.finished)
        return t("and", *checks)

    def queries(self):
        t, q = self.t, self.q
        domain = self.inputs()
        current, same = self.capture()
        n, _, _, _, _, held, key = q.names[:7]
        up = t("=", self.op, "3")
        footer = t("*", "2", n)
        row = t("and", t(">=", self.slot, "0"), t("<", self.slot, footer))
        cases = {
            "press": t("and", t("=", self.op, "1"), row),
            "drag": t("and", t("=", self.op, "2"), same),
            "moved": t("and", up, same, row, t(">", held, self.slot)),
            "replaced": t("and", up, row, t("=", held, self.slot), t(">=", key, "0"),
                          t("distinct", key, current)),
            "button": t("and", up, row, t("=", key, current), t("=", held, t("+", self.slot, "1")),
                        t("=", t("mod", self.slot, "2"), "0")),
            "outside": t("and", up, t("=", self.slot, MISS), t("=", held, "0")),
            "add": t("and", up, same, t("=", self.slot, footer)),
            "timing": t("and", up, same, t(">", self.slot, footer)),
        }
        scripts = {"domain-"+name: q.script("false", t("and", domain, pred))
                   for name, pred in cases.items()}
        self.run(self.pointer, q.names[12:16], "true", 2, 0)
        require(self.transfer is not None, "missing activation")
        q.lines.append(f"(define-fun answer () Int {self.transfer[1]})")
        scripts["safety"] = q.script(t("and", *q.safety), domain)
        scripts["capture"] = q.script(self.result(current, same), domain)
        before = button(t, q.names[7], *q.names[9:12])
        after = button(t, *(self.globals[k] for k in (HOVER, SIZE, ORIGIN, FRAME)))
        scripts["invariant"] = q.script(after, t("and", domain, before))
        return scripts


def verify(task, model, edit, output=None):
    pointer = Pointer(task, model, edit)
    checks = pointer.verify("pointer", output)
    r = pointer.r
    return dict(identity_entry=r.identity, highlight_entry=r.highlight, cancel_entry=r.cancel,
                pointer_entry=r.pointer, end=r.end, **checks)
