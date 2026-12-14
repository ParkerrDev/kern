"""Compare drawing loop expressions, calls and control flow with independent recurrences."""
from .canvas_decode import COLORS, ITEMS, STARTS, TEXT
from .module_replay import require
from .todo_clock import NOW
from .todo_edits import EXITS, ROWS
from .todo_pointer import COUNT, OFFSET


INVERSE = {"<": ">=", ">": "<=", "<=": ">", ">=": "<", "=": "distinct", "distinct": "="}


def variable(i):
    return f"v{i}"


class Statements:
    """Fold only straight-line expressions. Keep every effect and every loop edge."""
    def __init__(self, decoder, slots, budgets):
        self.decoder, self.budgets = decoder, budgets
        self.frame = 16+slots*8
        self.peak = self.frame
        self.stack, self.forms, self.starts = [], [], {}
        self.a = self.b = None

    def call(self, op):
        kind, address, n = op[:3]
        require(n == len(self.stack) and address in self.budgets, "unrecognized drawing loop call")
        self.peak = max(self.peak, self.frame+n*8+self.budgets[address])
        args = tuple(self.stack)
        self.stack.clear()
        if address == self.decoder.at.colors:
            require(op == ("call", address, 0), "bad background call")
            return COLORS[0]
        return ("invoke", address, op[3] if kind == "preserve" else 0, *args)

    def expression(self, op):
        kind, a = op[0], self.a
        b, self.b = self.b, None
        if kind == "save":
            require(a is not None, "undefined expression")
            self.stack.append(a)
            self.peak = max(self.peak, self.frame+8*len(self.stack))
            return None
        if kind == "swap":
            require(a is not None and self.stack, "missing drawing operand")
            self.b = a
            return self.stack.pop()
        if kind in ("math", "test", "branch"):
            rhs = op[-1]
            if isinstance(rhs, tuple):
                rhs = self.input(rhs)
            return op[-2], a, b if rhs is None else rhs
        if kind in ("mask", "shl", "shr", "quot", "rem"):
            return kind, a, b
        if kind == "table":
            require(op[1] in (TEXT, STARTS), "wrong drawing text table")
            return ("text" if op[1] == TEXT else "starts"), a
        if kind == "field":
            return (*op, a)
        require(a is None and b is None, "abandoned drawing expression")
        if kind in ("call", "preserve"):
            return self.call(op)
        return self.input(op)

    def input(self, op):
        kind, i = op
        if kind == "lit":
            return i
        if kind == "arg":
            return f"a{i}"
        if kind == "get":
            return ("global", i)
        require(kind == ("use" if self.decoder.registers else "load"), "unexpected loop operand")
        return variable(i)

    def branch(self, op):
        target = op[1]
        if op[0] == "repeat":
            return ("if", (op[3], variable(op[2]), op[4]), target)
        if op[0] == "jump":
            return ("jump", target)
        test = self.expression(op)
        # ARM comparisons materialize a bit before testing it. The native
        # short circuit in draw_list shares one test of the accumulated bit.
        if test[0] == "=" and test[2] == 0 and isinstance(test[1], tuple) and test[1][0] in INVERSE:
            cmp, x, y = test[1]
            test = INVERSE[cmp], x, y
        if target == self.decoder.region.reject:
            require(test[0] == "distinct" and test[2] == 0, "wrong return status test")
            return "check", test[1]
        return "if", test, target

    def statement(self, op):
        kind = op[0]
        if kind in ("branch", "jump", "repeat"):
            if kind != "branch":
                require(self.a is None, "unexpected loop accumulator")
            return self.branch(op)
        if kind in ("bind", "store"):
            require(kind == ("bind" if self.decoder.registers else "store"), "wrong local storage")
            return "set", variable(op[1]), self.a
        if kind == "inc":
            require(self.a is None, "unexpected increment input")
            return op
        if kind in ("return", "append"):
            return kind, self.a
        self.a = self.expression(op)
        return None

    def read(self, code):
        start = True
        shared, zero_edges = {}, set()
        for pc, op in code.items():
            if start:
                self.starts[pc] = len(self.forms)
            step = self.statement(op)
            start = step is not None
            if start:
                require(not self.stack and self.b is None, "live operand across statement")
                if step[0] == "if" and op[0] == "branch" and op[2:] == ("=", 0):
                    zero_edges.add(len(self.forms))
                    shared[pc] = len(self.forms)
                self.forms.append(step)
                self.a = None
        # The short circuit bypasses the second comparison with a known
        # zero. Its destination must itself branch to the loop exit on zero.
        result = []
        for i, form in enumerate(self.forms):
            if form[0] in ("jump", "if"):
                dest = form[-1]
                if dest in shared and dest not in self.starts:
                    require(i in zero_edges, "wrong short circuit")
                    result.append(("short", form[1], shared[dest]))
                    continue
                require(dest in self.starts, "branch splits a drawing expression")
                form = (*form[:-1], self.starts[dest])
            result.append(form)
        return result


def label(at):
    # a0 is the last argument, a6 the first. v0 points at the first
    # character. The record writer clears all 32 bytes before this loop.
    number, place = "a0", "v2"
    digit = ("rem", ("quot", number, place), 10)
    return [
        ("set", "v0", ("+", 32, ("*", 60, ("global", ITEMS)))),
        ("check", ("invoke", at.emit, 1, "a6", "a5", "a4", "a3", 16, 0, "a2")),
        ("set", "v1", ("starts", "a1")),
        ("if", ("=", ("text", "v1"), 0), 7),
        ("append", ("text", "v1")), ("inc", 1), ("jump", 3),
        ("if", ("<=", number, 0), 16),
        ("set", place, 1),
        ("if", (">", place, ("quot", number, 10)), 12),
        ("set", place, ("*", place, 10)), ("jump", 9),
        ("jump", 15),
        ("append", ("+", 48, digit)),
        ("set", place, ("quot", place, 10)),
        ("if", (">", place, 0), 13),
        ("return", 0),
    ]


def fade():
    shift, color, background = "v1", "v2", "v3"
    delta = ("quot", ("*", ("-", color, background), "a0"), 10000)
    lane = ("shl", ("+", background, delta), shift)
    return [
        ("set", "v0", 0), ("set", shift, 0), ("if", (">=", shift, 24), 8),
        ("set", color, ("mask", ("shr", "a1", shift), 255)),
        ("set", background, ("mask", ("shr", COLORS[0], shift), 255)),
        ("set", "v0", ("+", "v0", lane)), ("set", shift, ("+", shift, 8)),
        ("jump", 2), ("return", "v0"),
    ]


def listing(at, scene, tween):
    n, offset, now = ("global", COUNT), ("global", OFFSET), ("global", NOW)
    i, frame, alpha, y, age, opacity = map(variable, range(6))

    def old(field, size):
        return "field", EXITS+field, 32, 16, size, i

    def live(field, size):
        return "field", ROWS+field, 16, 65536, size, i

    top = ("-", ("+", 40, ("*", 40, i)), offset)
    return [
        ("check", ("invoke", at.emit, 0, 3, 24, 40, 312, 149, 0, 0)),
        ("set", i, 0), ("jump", 9),
        ("if", ("<=", old(24, 8), now), 8),
        ("set", frame, ("-", 15, ("-", old(24, 8), now))),
        ("set", alpha, ("invoke", tween, 2, 16, frame, 10000, 0)),
        ("if", ("=", alpha, 0), 8),
        ("check", ("invoke", at.row, 3, old(0, 4), old(4, 4), old(16, 8), alpha, -2)),
        ("inc", 0), ("if", ("<", i, 16), 3),
        ("set", i, ("quot", offset, 40)),
        ("short", (">=", i, n), 12),
        ("if", (">=", top, ("-", "a0", 12)), 21),
        ("set", y, ("invoke", scene, 3, 10, n, offset, i, 0, 0, 0)),
        ("set", age, ("-", now, live(8, 8))),
        ("set", opacity, 10000), ("if", (">=", age, 15), 18),
        ("set", opacity, ("invoke", tween, 6, 15, age, 0, 10000)),
        ("check", ("invoke", at.row, 6, live(0, 4), live(4, 4), y, opacity, ("*", 2, i))),
        ("inc", 0), ("jump", 11),
        ("check", ("invoke", at.emit, 6, 4, 0, 0, 0, 0, 0, 0)),
        ("return", 0),
    ]


def verify_loop(decoder, budgets, name, spec, slots):
    reader = Statements(decoder, slots, budgets)
    code = decoder.code(name)
    require(reader.read(code) == spec, f"different native {name} recurrence")
    return reader.peak
