"""Check native Todo display records, list walks, row geometry and the last stream write."""
from dataclasses import replace

from . import canvas_loops as loops
from .canvas_decode import CANVAS, CAPACITY, COLORS, ITEMS, STARTS, TEXT, TITLES, CanvasDecoder
from .module_replay import require
from .program_logic import num
from .task_execution import TaskExecution
from .todo_clock import STEP
from .todo_edits import BAR, GLOBALS
from .todo_invariants import within
from .todo_pointer import FOCUS, KEYBOARD, PRESSED, SIZE, TIMED
from .todo_stream import STREAMS, signed32
from .todo_update import UPDATE

UINT = 4294967295
POINTER = "canvas_base"
BG, CARD, INK, MUTED, TRACK, OFF, BLUE, ON_PRESS, OFF_PRESS = map(num, COLORS)


def inside(t, value, limit):
    return within(t, value, 0, limit)


def record_domain(t, args):
    kind, x, y, w, h, radius, color = args
    return t("and", signed32(t, x), signed32(t, y),
             *(inside(t, v, UINT) for v in (kind, w, h, radius, color)))


def footer(t, n):
    return t("+", "52", t("imin", "149", t("imax", "0", t("-", t("*", "40", n), "4"))))


class Canvas(TaskExecution):
    decoder_type = CanvasDecoder

    def __init__(self, task, model, count):
        super().__init__(task, model, count)
        self.at = self.decoder.at
        require(ITEMS+8 <= self.storage and CANVAS+CAPACITY <= GLOBALS[0], "short drawing arena")
        self.stores = []

    def scripts(self, domain, witnesses, properties):
        t, q = self.t, self.q
        q.lines.append(f"(define-fun answer () Int {q.names[0]})")
        scripts = {"domain-"+name: q.script("false", t("and", domain, p)) for name, p in witnesses.items()}
        scripts["safety"] = q.script(t("and", *q.safety), domain)
        for name, prop in properties.items():
            scripts[name] = q.script(prop, domain)
        return scripts

    def returned(self):
        t = self.t
        require(len(self.finished) == 1, "missing or extra drawing return")
        path, value = self.finished[0]
        return t("and", path, t("=", value, "0"))

    def step(self, s, op, args):
        t = self.t
        if op[0] == "record":
            require(len(s.stack) == 1, "bad canvas store stack")
            offset, width = s.stack[0], op[1]
            self.q.obligation(s.path, inside(t, offset, CAPACITY-width))
            if width == 4:
                self.q.obligation(s.path, inside(t, s.a, UINT))
            self.stores.append((width, s.path, offset, s.a))
            return replace(s, stack=())
        return super().step(s, op, args)


class Record(Canvas):
    def step(self, s, op, args):
        if op[0] == "mask":
            require(s.b == num(UINT), "wrong signed coordinate mask")
            return replace(s, a=self.t("mod", s.a, "4294967296"))
        return super().step(s, op, args)

    def queries(self):
        t = self.t
        i, *args = self.q.names
        self.globals, self.writable = {ITEMS: i}, {ITEMS}
        domain = t("and", inside(t, i, 127), record_domain(t, args))
        self.run(self.decoder.code("emit"), args, "true", 1, 0)
        checks = [self.returned(), t("=", self.globals[ITEMS], t("+", i, "1"))]
        # A negative coordinate occupies its two's complement 32-bit word.
        fields = [t("ite", t("<", x, "0"), t("+", x, "4294967296"), x) for x in args]
        require([w for w, *_ in self.stores] == [4]*7+[8]*4, "wrong drawing record layout")
        position = t("+", "4", t("*", "60", i))
        for (width, path, at, value), expected in zip(self.stores, fields+["0"]*4, strict=True):
            checks.extend((path, t("=", position, at), t("=", value, expected)))
            position = t("+", position, num(width))
        return self.scripts(domain, {"first": t("=", i, "0"), "last": t("=", i, "127"),
                                     "negative": t("<", args[1], "0")}, {"bytes": t("and", *checks)})


class Commands(Canvas):
    def __init__(self, task, model, count, budgets):
        super().__init__(task, model, count)
        self.budgets = budgets
        self.commands = []
        self.fades = []
        self.sent = None

    def effect(self, s, target, args):
        t, at = self.t, self.at
        require(not self.stores, "command emitted after header")
        self.commands.append((s.path, target, args))
        if target == at.label:
            k, x, y, w, color, title, number = args
            self.q.obligation(s.path, t("and", inside(t, title, 6), inside(t, number, UINT),
                                        t("=>", t("distinct", number, "0"), t("=", title, "3"))))
            args = k, x, y, w, "16", "0", color
        if target != at.listing:
            self.q.obligation(s.path, record_domain(t, args))
        if ITEMS in self.globals:
            current = self.globals[ITEMS]
            amount = self.extra if target == at.listing else "1"
            end = t("+", current, amount)
            self.q.obligation(s.path, t("and", t(">=", current, "0"), t("<=", end, "128")))
            self.globals[ITEMS] = t("ite", s.path, end, current)
        return "0"

    def call(self, s, pc, op, nested):
        t, at = self.t, self.at
        _, target, n = op
        require(not nested and n <= len(s.stack) and self.sent is None, "bad canvas call")
        if target in self.decoder.palette:
            require(n == 0, "bad palette arity")
            self.reserve(16)
            return replace(s, a=num(self.decoder.palette[target]))
        args = s.stack[-n:]
        if target == self.engine.program.entry:
            require(n == 7, "bad model arity")
            value = self.pure(target, args, s.path)
        else:
            require(target in self.budgets, "unexpected drawing call")
            self.reserve(self.budgets[target])
            if target == at.fade:
                require(n == 2 and len(self.fades) < 4, "unexpected fade")
                self.q.obligation(s.path, t("and", inside(t, args[0], 0xffffff), inside(t, args[1], 10000)))
                value = self.shades[len(self.fades)]
                self.fades.append((s.path, target, args))
            else:
                require(n == len(s.stack) and target in (at.emit, at.label, at.listing)
                        and n == (1 if target == at.listing else 7), "bad drawing arguments")
                value = self.effect(s, target, args)
        return replace(s, a=value, stack=s.stack[:-n])

    def matches(self, actual, expected):
        t, checks = self.t, []
        require(len(actual) == len(expected), "missing or extra drawing command")
        for (path, target, args), (active, callee, *values) in zip(actual, expected, strict=True):
            require(target == callee and len(args) == len(values), "wrong drawing command")
            comparisons = [t("=", a, num(b) if isinstance(b, int) else b)
                           for a, b in zip(args, values, strict=True)]
            checks.extend((t("=", path, active), t("=>", active, t("and", *comparisons))))
        return t("and", *checks)


class Row(Commands):
    def queries(self):
        t, at = self.t, self.at
        key, mark, y, alpha, slot, pressed, timed, size, keys, focus, *self.shades = self.q.names
        self.globals = {PRESSED: pressed, TIMED: timed, SIZE: size, KEYBOARD: keys, FOCUS: focus}
        domain = t("and", inside(t, key, UINT-1), inside(t, mark, 1), within(t, y, -2147483648, 2147483619),
                   inside(t, alpha, 10000), within(t, slot, -2, 131070), inside(t, timed, 1),
                   inside(t, size, 10000), inside(t, keys, 1), *(inside(t, c, 0xffffff) for c in self.shades))
        self.run(self.decoder.code("row"), self.q.names[:5], "true", 5, 0)
        require(not self.stores, "row bypasses record writer")
        live = t(">=", slot, "0")
        down = t("and", live, t("=", pressed, slot))
        active = t("and", live, t("=", keys, "1"))
        ring = t("and", active, t("=", focus, slot))
        line = t("and", active, t("=", focus, t("+", slot, "1")))
        rad = t("ite", t("and", down, t("=", timed, "1"), t(">=", size, "6250")), "7", "8")
        diameter = t("*", "2", rad)
        done = t("=", mark, "1")
        color = t("ite", t("and", down, t(">", size, "0")), t("ite", done, ON_PRESS, OFF_PRESS),
                  t("ite", done, BLUE, OFF))
        title = t("imin", key, "3")
        suffix = t("ite", t(">=", key, "3"), t("+", key, "1"), "0")
        shades = [("true", at.fade, c, alpha) for c in (CARD, color, t("ite", done, MUTED, INK), MUTED)]
        bg, check, text, muted = self.shades
        def top(p):
            return t("+", y, num(p))

        commands = [
            ("true", at.emit, 0, 24, y, 312, 36, 6, bg),
            (ring, at.emit, 0, 32, top(6), 24, 24, 12, BLUE),
            (ring, at.emit, 0, 34, top(8), 20, 20, 10, CARD),
            ("true", at.emit, 0, t("-", "44", rad), t("-", top(18), rad), diameter, diameter, rad, check),
            ("true", at.label, 1, 64, top(10), 202, text, title, suffix),
            ("true", at.label, 2, 278, top(10), 46, muted, 4, 0),
            (line, at.emit, 0, 278, top(28), 46, 2, 1, BLUE)]
        return self.scripts(domain, {"exit": t("=", slot, num(-2)), "ring": ring, "line": line,
                                     "last": t("=", key, num(UINT-1))},
                            {"colors": self.matches(self.fades, shades),
                             "records": t("and", self.matches(self.commands, commands), self.returned())})


class Walk(Canvas):
    """Check the three pure calls in the list recurrence on arbitrary eligible indices."""
    def rate(self, age, curve):
        rate = "10000"
        for i, v in enumerate(curve):
            rate = self.t("ite", self.t("=", age, num(i)), num(v), rate)
        return rate

    def queries(self):
        t = self.t
        n, offset, i, now, born, until = self.q.names
        limit = t("imax", "0", t("-", t("*", "40", n), "153"))
        first = t("div", offset, "40")
        top = t("-", t("+", "40", t("*", "40", i)), offset)
        age = t("-", now, born)
        left = t("-", until, now)
        frame = t("-", "15", left)
        domain = t("and", inside(t, n, 65536), self.bounds(offset, limit),
                   t(">=", i, first), t("<", i, n), t("<", top, t("-", footer(t, n), "12")),
                   t(">", now, "0"), self.bounds(born, now), within(t, left, 1, 15))
        y = self.pure(self.engine.program.entry, ("10", n, offset, i, "0", "0", "0"), "true")
        fade = self.pure(self.tween, ("16", frame, "10000", "0"), "true")
        grow = self.pure(self.tween, ("15", age, "0", "10000"), t("<", age, "15"))
        opening = self.rate(age, (0, 1348, 2603, 3781, 4883, 5907, 6846, 7694, 8438, 9065, 9555, 9880))
        closing = self.rate(frame, (0, 1492, 2872, 4157, 5348, 6440, 7422, 8282, 9002, 9555, 9904))
        position = t("and", t("=", y, top), within(t, top, 1, 188), t("<", i, t("+", first, "5")))
        curves = t("and", t("=", fade, t("-", "10000", closing)), inside(t, fade, 10000),
                   t("=>", t("<", age, "15"), t("and", t("=", grow, opening), inside(t, grow, 10000))))
        return self.scripts(domain, {"first": t("=", i, first), "fifth": t("=", i, t("+", first, "4")),
                                     "last": t("=", i, "65535"), "faded": t("=", left, "1")},
                            {"position": position, "curves": curves})


class Frame(Commands):
    def step(self, s, op, args):
        if self.sent is not None:
            require(op == ("lit", 0), "unexpected work after final stream write")
        if op[0] == "base":
            require(op[1] == CANVAS, "wrong display buffer")
            return replace(s, a=POINTER)
        if op[0] == "output":
            require(len(self.stores) == 1, "missing canvas header before output")
            require(len(s.stack) == 5 and s.stack[:4] == ("1", POINTER, "7684", "0"),
                    "wrong canvas stream arguments")
            self.sent = s.path, s.stack[4]
            self.reserve(32)
            return replace(s, stack=(), a=s.stack[4])
        if op[0] == "quot":
            require(s.b == "1000", "wrong bar scale")
            return replace(s, a=self.t("quot", s.a, "1000"))
        return super().step(s, op, args)

    def queries(self):
        t, at = self.t, self.at
        n, serial, pos, timed, pressed, size, keys, focus, stale, self.extra = self.q.names
        self.globals = {GLOBALS[0]: n, GLOBALS[2]: serial, TIMED: timed, PRESSED: pressed,
                        BAR[0]: pos, SIZE: size, KEYBOARD: keys, FOCUS: focus, ITEMS: stale}
        self.writable = {ITEMS}
        last = t("*", "2", n)
        foot = t("and", t("=", keys, "1"), t(">=", focus, last))
        domain = t("and", inside(t, n, 65536), inside(t, serial, UINT), within(t, pos, -312000, 624000),
                   inside(t, timed, 1), inside(t, size, 10000), inside(t, keys, 1),
                   within(t, self.extra, 2, 88), t("=>", foot, t("<=", self.extra, "86")))
        code = self.decoder.code("draw")
        require(list(code.values())[:2] == [("lit", 0), ("put", ITEMS)] and
                list(code.values()).count(("put", ITEMS)) == 1, "wrong canvas reset")
        self.run(code, (), "true", 5, 0)
        require(len(self.stores) == 1 and self.sent and not self.fades, "wrong canvas header or send")
        width = t("imin", "312", t("div", t("+", pos, "500"), "1000"))
        bar = footer(t, n)
        visible = t(">", width, "0")
        x = t("ite", t("and", t("=", pressed, last), t(">=", size, "5000")), "25", "24")
        enabled = t("and", t("<", n, "65536"), t("<", serial, num(UINT)))
        add = t("ite", enabled, BLUE, MUTED)
        mode = t("ite", t("=", timed, "1"), BLUE, MUTED)
        below = t("+", bar, "17")
        commands = [
            ("true", at.emit, 0, 0, 0, 360, 240, 0, BG),
            ("true", at.emit, 0, 24, 24, 312, 4, 2, TRACK),
            (visible, at.emit, 0, 24, 24, width, 4, 2, BLUE),
            ("true", at.listing, bar),
            ("true", at.label, 2, x, bar, 63, add, 5, 0),
            ("true", at.label, 2, 258, bar, 78, mode, 6, 0),
            (t("and", foot, t("=", focus, last)), at.emit, 0, 24, below, 63, 2, 1, BLUE),
            (t("and", foot, t(">", focus, last)), at.emit, 0, 258, below, 78, 2, 1, BLUE)]
        records = t("+", "4", self.extra, t("bit", visible), t("bit", foot))
        size = t("+", "4", t("*", "60", records))
        word, path, at, count = self.stores[0]
        require(word == 4, "wrong canvas header width")
        result = t("and", path, t("=", at, "0"), t("=", count, records), self.sent[0],
                   t("=", self.sent[1], size), within(t, records, 6, 93), self.returned())
        return self.scripts(domain, {"empty": t("=", n, "0"), "full": t("=", n, "65536"),
                                     "footer": foot, "maximum": t("=", records, "93")},
                            {"geometry": self.matches(self.commands, commands), "output": result})


def verify(task, model, record, output=None):
    writer = Record(task, model, 8)
    d, at = writer.decoder, writer.at
    stream = STREAMS[model.cpu]
    require(record["code_end"] == at.colors and STEP[model.cpu][1] == at.emit
            and stream.draw == at.draw, "disconnected drawing code")
    parts = [writer.verify("record", output)]
    budgets = {at.colors: 16, at.emit: writer.peak}
    budgets[at.label] = loops.verify_loop(d, budgets, "label", loops.label(at), 3)
    budgets[at.fade] = loops.verify_loop(d, budgets, "fade", loops.fade(), 4)
    require(max(map(len, TITLES)) <= 15 and len(TITLES[3]) == 5, "caption too long")
    base = (stream.end+7)//8*8
    require(not any(task[stream.end:base]) and d.tables == {base: len(TEXT), base+8*len(TEXT): len(STARTS)}
            and base+8*(len(TEXT)+len(STARTS)) == record["tables_start"], "bad caption table layout")
    row = Row(task, model, 14, budgets)
    parts.append(row.verify("row", output))
    budgets[at.row] = row.peak
    walk = Walk(task, model, 6)
    # The fourth function from the end is the curve evaluator. Check its
    # entire result domain below, independently of the original function name.
    walk.tween = list(model.functions)[-4]
    parts.append(walk.verify("visible", output))
    for fn in (model.entry, walk.tween):
        budgets[fn] = model.functions[fn].budget
    spec = loops.listing(at, model.entry, walk.tween)
    budgets[at.listing] = loops.verify_loop(d, budgets, "list", spec, 6)
    frame = Frame(task, model, 10, budgets)
    parts.append(frame.verify("canvas", output))
    require(frame.peak <= frame.budget, "drawing stack exceeds module limit")
    return dict(entry=at.draw, end=UPDATE[model.cpu][0], helpers=vars(at), text_start=base,
                text_end=record["tables_start"], stack_bytes=frame.peak, max_items=93, max_bytes=5584,
                safety_checks=sum(p["safety_checks"] for p in parts),
                queries={key: value for part in parts for key, value in part["queries"].items()})
