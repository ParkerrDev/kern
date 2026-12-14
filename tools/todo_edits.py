"""Symbolically execute the entire activate procedure, using its actual pure callees."""
from dataclasses import replace
import struct

from .module_replay import require
from .program_logic import Query, num
from .program_replay import Execution, State, digest, solve, solver_path
from .task_decode import TaskDecoder

ROWS = 152
CAPACITY = 65536
EXTENT = 16 * CAPACITY
EXITS = ROWS + EXTENT
ROW = {ROWS: 0, ROWS+4: 1, ROWS+8: 2}
EXIT = {EXITS: 0, EXITS+4: 1, EXITS+16: 2, EXITS+24: 3}
GLOBALS = (0x1020a0, 0x1020a8, 0x1020b0, 0x1020b8, 0x1020c0, 0x1020c8, 0x1020d0,
           0x102138, 0x102140, 0x102148)
BAR = (0x1020f0, 0x1020f8, 0x102100, 0x102108, 0x102110)
PTR = "row_base"


class Edit:
    def __init__(self, task, model):
        # args 0..9 are the globals in address order. Then come slot,
        # animate, selected checked bit and key, and the row being observed.
        # Six fields describe the observed and following rows. The last
        # five inputs are the existing progress bar animation state.
        self.q = Query(26)
        self.t = self.q.term
        self.engine = Execution(model, self.q)
        decoder = TaskDecoder(task, model.cpu)
        self.r = r = decoder.region
        storage, entry, _, budget = struct.unpack_from("<IIQQ", task, 8)
        require(GLOBALS[-1]+8 <= storage and r.end <= entry, "short Todo arena or code")
        self.retarget = decoder.block(r.retarget, r.remove, 1)
        self.remove = decoder.block(r.remove, r.activate, 0)
        self.activate = decoder.block(r.activate, r.end, 9)
        require(len(decoder.copies) == 1, "expected one row copy")
        self.copy = decoder.copies[0]
        self.depth = 0
        self.budget = budget
        self.exits = []
        self.transfers = []
        self.finished = []
        self.moves = []
        self.written = "false"
        self.globals = dict(zip(GLOBALS, self.q.names[:10], strict=True))
        self.globals.update(zip(BAR, self.q.names[21:], strict=True))
        self.row = self.q.names[15:18]
        self.index = self.t("quot", self.q.names[10], "2")

    def bounds(self, value, upper):
        return self.t("and", self.t("<=", "0", value), self.t("<=", value, upper))

    def field(self, s, op):
        kind, base, stride, count, width = op
        t, check = self.t, self.q.obligation
        read = kind == "field"
        require(read or s.stack, "missing record index")
        i = s.a if read else s.stack[-1]
        require(i is not None and s.a is not None, "uninitialized field operand")
        check(s.path, self.bounds(i, num(count-1)))
        if not read and width == 4:
            check(s.path, self.bounds(s.a, "4294967295"))
        if base in ROW:
            k = ROW[base]
            require((stride, count, width) == (16, CAPACITY, (4, 4, 8)[k]), "bad row access")
            if read:
                require(k in (0, 1), "unexpected row read")
                check(s.path, t("and", t("=", i, self.index), t("<", i, self.q.names[0]),
                                t("not", self.written)))
                return replace(s, a=self.q.names[13-k])
            hit = t("and", s.path, t("=", self.q.names[14], i))
            self.row[k] = t("ite", hit, s.a, self.row[k])
            self.written = t("or", s.path, self.written)
        else:
            require(not read and base in EXIT and (stride, count) == (32, 16)
                    and width == (4, 4, 8, 8)[EXIT[base]], "bad animation write")
            self.exits.append((s.path, EXIT[base], i, s.a))
        return replace(s, stack=s.stack[:-1])

    def move(self, s):
        require(len(s.stack) == 7, "wrong move arity")
        dst, cap, offset, src, size, start, length = s.stack
        require(dst == src == PTR and PTR not in (cap, offset, size, start, length),
                "move must use row pointers")
        t, q = self.t, self.q
        # The forward path compares dst - src modulo 2^64 with length.
        # With src = dst+16 this unsigned distance is always 2^64-16.
        n, i, total = q.names[0], self.index, num(EXTENT)
        valid = t("and", t("=", cap, total), t("=", size, total),
                  self.bounds(offset, total), self.bounds(start, total),
                  self.bounds(length, t("-", total, start)),
                  self.bounds(length, t("-", total, offset)),
                  t("=", offset, t("*", "16", i)), t("=", start, t("+", offset, "16")),
                  t("=", t("+", start, length), t("*", "16", n)),
                  t("not", self.written))
        q.obligation(s.path, valid)
        self.moves.append(s.path)
        # TodoRows.shift_bytes for one universally quantified physical row.
        p = q.names[14]
        shifted = t("and", s.path, t("<=", i, p), t("<", p, t("-", n, "1")))
        self.row = [t("ite", shifted, after, old)
                    for old, after in zip(self.row, q.names[18:21], strict=True)]
        self.written = t("or", self.written, s.path)
        return replace(s, a="0", b=None, stack=())

    def call(self, s, pc, op, nested):
        _, target, n = op
        require(0 < n <= len(s.stack) and PTR not in s.stack, "invalid edit call")
        args = s.stack[-n:]
        if target == self.r.remove:
            require(not nested and n == 3 and not self.moves, "bad removal call")
            result = self.run(self.remove, args, s.path, 0, self.depth)
        elif target == self.r.retarget:
            require(not nested and len(s.stack) == n == 1 and not self.transfers
                    and pc == list(self.activate)[-2], "bad retarget call")
            self.transfers.append((s.path, args[0]))
            result = self.run(self.retarget, args, s.path, 1, self.depth)
        else:
            fn = self.engine.program.functions.get(target)
            require(fn is not None and self.depth + fn.budget <= self.budget, "bad pure call")
            result = self.engine.run(target, args, s.path)
        return replace(s, a=result, b=None, stack=s.stack[:-n])

    def operand(self, s, source, args):
        if source is None:
            require(s.b is not None, "uninitialized right operand")
            return s.b
        return num(source) if isinstance(source, int) else s.read(source, args)

    def step(self, s, op, args):
        t, check = self.t, self.q.obligation
        kind = op[0]
        if kind in ("get", "put"):
            require(op[1] in self.globals, "unexpected global access")
            old = self.globals[op[1]]
            if kind == "get":
                return replace(s, a=old)
            require(s.a is not None and op[1] not in GLOBALS[6:8], "invalid global store")
            self.globals[op[1]] = t("ite", s.path, s.a, old)
        elif kind == "base":
            require(op[1] == ROWS, "not the row allocation")
            return replace(s, a=PTR)
        elif kind == "scale":
            check(s.path, self.bounds(s.a, num(CAPACITY)))
            return replace(s, a=t("*", "16", s.a))
        elif kind == "move":
            return self.move(s)
        elif kind in ("field", "write"):
            return self.field(s, op)
        elif kind == "half":
            return replace(s, a=t("quot", s.a, "2"))
        elif kind == "mod16":
            check(s.path, t(">=", s.a, "0"))
            return replace(s, a=t("mod", s.a, "16"))
        elif kind in ("math", "test"):
            value = t(op[1], s.a, self.operand(s, op[2], args))
            if kind == "test":
                return replace(s, a=t("bit", value))
            check(s.path, t("fits", value))
            return replace(s, a=value)
        else:
            return self.engine.step(s, op, args)
        return s

    def run(self, code, args, path, slots, parent):
        # Every effect is guarded by its reachability predicate. Processing
        # in address order is valid because all task edges go forward.
        t, join = self.t, self.engine.merge
        s = State(path, (None,) * slots)
        pending, result = {}, None
        for pc, op in code.items():
            if pc in pending:
                s = join(s, pending.pop(pc))
            kind = op[0]
            require(s is not None, "unreachable edit instruction")
            require(s.a != PTR or kind == "save", "row pointer escapes")
            self.depth = parent + 16 + 8*(slots + len(s.stack))
            require(self.depth + 8 <= self.budget, "short task stack")
            if kind in ("jump", "branch"):
                taken = s
                if kind == "branch":
                    test = t(op[2], s.a, self.operand(s, op[3], args))
                    taken = replace(s, path=t("and", s.path, test))
                    s = replace(s, path=t("and", s.path, t("not", test)))
                else:
                    s = None
                if op[1] == self.r.reject:
                    self.q.obligation(taken.path, "false")
                else:
                    pending[op[1]] = join(pending.get(op[1]), replace(taken, b=None))
            elif kind == "return":
                require(not s.stack and s.a is not None, "unbalanced return")
                if parent:
                    require(pc == max(code), "early nested return")
                    result = s.a
                else:
                    self.finished.append((s.path, s.a))
                s = None
            elif kind == "call":
                s = self.call(s, pc, op, bool(parent))
            else:
                s = self.step(s, op, args)
            if s and kind != "swap":
                s = replace(s, b=None, a=None if kind == "save" else s.a)
        require(not pending and (not parent or result is not None), "incomplete edit")
        return result

    def inputs(self):
        """One consistent snapshot. The probe can name any physical row, even an inactive one."""
        t, bound = self.t, self.bounds
        n, done, serial, mode, y, _, keyboard, now, _, cursor = self.q.names[:10]
        slot, animate, mark, key, probe = self.q.names[10:15]
        footer = t("*", "2", n)
        selected = t("and", t("<=", "0", slot), t("<", slot, footer))
        usable = t("and", t("<=", mark, done),
                   t("<=", t("-", "1", mark), t("-", n, done)))
        bottom = t("imax", "0", t("-", t("*", "40", n), "153"))
        return t("and", bound(n, "65536"), bound(done, n), t("<=", n, serial),
                 bound(serial, "4294967295"), bound(mode, "1"), bound(y, bottom),
                 bound(keyboard, "1"), bound(now, "9223372036854775792"), bound(cursor, "15"),
                 bound(animate, "1"), bound(mark, "1"), bound(key, "4294967295"),
                 bound(probe, "65535"), t("=>", selected, usable))

    def actions(self):
        t = self.t
        n, _, serial, mode = self.q.names[:4]
        slot, animate = self.q.names[10:12]
        footer = t("*", "2", n)
        row = t("and", t("<=", "0", slot), t("<", slot, footer))
        odd = t("=", t("mod", slot, "2"), "1")
        remove = t("and", row, odd)
        toggle = t("and", row, t("not", odd))
        add = t("and", t("=", slot, footer), t("<", n, "65536"),
                t("<", serial, "4294967295"))
        change = t("=", slot, t("+", footer, "1"))
        timed = t("and", t("=", mode, "1"), t("=", animate, "1"))
        return add, remove, toggle, change, timed

    def result(self):
        t, q = self.t, self.q
        n, done, serial, mode, y, focus, keyboard, now, busy, cursor = q.names[:10]
        slot, animate, mark, key = q.names[10:14]
        add, remove, toggle, change, timed = self.actions()
        commit = t("or", add, remove, toggle, change)
        new = t("-", t("+", n, t("bit", add)), t("bit", remove))
        count = t("ite", toggle, t("+", done, t("-", "1", t("*", "2", mark))),
                  t("ite", remove, t("-", done, mark), done))
        dest = t("ite", add, t("+", slot, "2"),
                 t("ite", t("and", remove, t("=", self.index, new)), t("-", slot, "1"), slot))
        scroll = self.scroll(n, y, new, dest, keyboard)
        until = t("+", now, "15")
        exiting = t("and", remove, timed)
        expected = [new, count, t("+", serial, t("bit", add)),
                    t("ite", change, t("-", "1", mode), mode),
                    t("ite", commit, scroll, y), t("ite", commit, dest, focus), keyboard, now,
                    t("ite", t("and", timed, t("or", add, remove)), until, busy),
                    t("ite", exiting, t("mod", t("+", cursor, "1"), "16"), cursor)]
        checks = [t("=", self.globals[k], v) for k, v in zip(GLOBALS, expected, strict=True)]
        checks.extend(self.bar_result(commit, new, count, expected[3], animate))
        checks.extend(self.row_result(add, remove, toggle, timed))
        top = t("-", t("*", "40", t("+", self.index, "1")), y)
        require(sorted(k for _, k, _, _ in self.exits) == [0, 1, 2, 3], "missing exit stores")
        for active, k, index, value in self.exits:
            checks.append(t("=", active, exiting))
            checks.append(t("=>", active, t("and", t("=", index, cursor),
                            t("=", value, (key, mark, top, until)[k]))))
        require(len(self.transfers) == len(self.moves) == 1 and self.finished, "missing edit paths")
        active, arg = self.transfers[0]
        checks.extend([t("=", self.moves[0], remove), t("=", active, commit),
                       t("=>", active, t("=", arg, animate)),
                       t("or", *(p for p, _ in self.finished))])
        checks.extend(t("=>", p, t("=", a, "0")) for p, a in self.finished)
        return t("and", *checks)

    def bar_result(self, commit, total, done, mode, animate):
        t = self.t
        pos, velocity, goal, origin, frame = self.q.names[21:]
        target = t("div", t("*", done, "312000"), t("imax", total, "1"))
        immediate = t("and", commit, t("=", animate, "0"))
        timed = t("=", mode, "1")
        reset = t("and", commit, t("=", animate, "1"),
                  t("or", timed, t("distinct", goal, target)))
        stop = t("or", immediate, t("and", reset, timed))
        values = (t("ite", immediate, target, pos), t("ite", stop, "0", velocity),
                  t("ite", commit, target, goal), t("ite", reset, pos, origin),
                  t("ite", immediate, "15", t("ite", reset, "0", frame)))
        return [t("=", self.globals[k], v) for k, v in zip(BAR, values, strict=True)]

    def scroll(self, n, y, new, dest, keyboard):
        t = self.t

        def limit(count):
            return t("imax", "0", t("-", t("*", "40", count), "153"))

        pinned = t("=", y, limit(n))
        offset = t("ite", pinned, limit(new), t("imin", y, limit(new)))
        reveal = t("and", t("=", keyboard, "1"), t("<", dest, t("*", "2", new)))
        top = t("*", "40", t("quot", dest, "2"))
        return t("ite", reveal, t("imin", top, t("imax", offset, t("-", top, "113"))), offset)

    def row_result(self, add, remove, toggle, timed):
        t, args = self.t, self.q.names
        n, serial, now, mark, probe = (args[i] for i in (0, 2, 7, 12, 14))
        inserted = t("and", add, t("=", probe, n))
        checked = t("and", toggle, t("=", probe, self.index))
        moved = t("and", remove, t("<=", self.index, probe), t("<", t("+", probe, "1"), n))
        fresh = (serial, "0", t("ite", timed, now, "0"))
        result = []
        for k, actual in enumerate(self.row):
            old = args[15+k]
            if k == 1:
                old = t("ite", checked, t("-", "1", mark), old)
            value = t("ite", inserted, fresh[k], t("ite", moved, args[18+k], old))
            result.append(t("=", actual, value))
        return result

    def queries(self):
        q, t = self.q, self.t
        domain = self.inputs()
        add, remove, toggle, change, timed = self.actions()
        n, _, serial = q.names[:3]
        slot = q.names[10]
        cases = {
            "add": t("and", add, timed, t("=", n, "0")),
            "toggle": toggle,
            "timing": change,
            "shift": t("and", timed, remove, t("=", slot, "1"), t("=", n, "65536")),
            "last": t("and", remove, t("=", slot, "131071")),
            "full": t("and", t("=", n, "65536"), t("=", slot, "131072")),
            "exhausted": t("and", t("=", n, "0"), t("=", slot, "0"),
                           t("=", serial, "4294967295")),
            "invalid": t("<", slot, "0"),
        }
        scripts = {"domain-"+case: q.script("false", t("and", domain, pred))
                   for case, pred in cases.items()}
        self.run(self.activate, q.names[10:12], "true", 9, 0)
        q.lines.append(f"(define-fun answer () Int {self.globals[GLOBALS[0]]})")
        safe = t("and", *q.safety)
        scripts["safety"] = q.script(safe, domain)
        scripts["state"] = q.script(self.result(), domain)
        return scripts


def verify(task, model, output=None):
    edit = Edit(task, model)
    solver = solver_path()
    queries = {}
    for name, script in edit.queries().items():
        solve(solver, script, name, edit.q.names)
        file = f"{model.cpu}-edit-{name}.smt2"
        queries[file] = digest(script.encode())
        if output is not None:
            (output / file).write_bytes(script.encode())
    start, loop, width = edit.copy
    return dict(remove_entry=edit.r.remove, activate_entry=edit.r.activate,
                retarget_entry=edit.r.retarget, end=edit.r.end, copy_entry=start,
                copy_loop=loop, block_bytes=width, safety_checks=len(edit.q.safety),
                pure_steps=edit.engine.steps, queries=queries)
