"""Symbolic execution of acyclic KSM1 procedures with path-guarded memory effects."""
from dataclasses import replace
import struct

from .module_replay import require
from .program_logic import Query, num
from .program_replay import Execution, State, digest, solve, solver_path
from .task_decode import TaskDecoder

PTR = "row_base"


class TaskExecution:
    decoder_type = TaskDecoder

    def __init__(self, task, model, arity):
        self.q = Query(arity)
        self.t = self.q.term
        self.engine = Execution(model, self.q)
        self.decoder = self.decoder_type(task, model.cpu)
        self.r = self.decoder.region
        self.storage, self.entry, _, self.budget = struct.unpack_from("<IIQQ", task, 8)
        self.depth = self.peak = 0
        self.finished = []
        self.globals = {}
        self.writable = set()

    def bounds(self, value, upper):
        return self.t("and", self.t("<=", "0", value), self.t("<=", value, upper))

    def reserve(self, extra):
        self.peak = max(self.peak, self.depth + extra)
        require(self.peak <= self.budget, "short task stack")

    def pure(self, target, args, path):
        fn = self.engine.program.functions.get(target)
        require(fn is not None, "unrecognized pure call")
        self.reserve(fn.budget)
        return self.engine.run(target, args, path)

    def verify(self, name, output):
        solver = solver_path()
        queries = {}
        for case, script in self.queries().items():
            solve(solver, script, case, self.q.names)
            file = f"{self.engine.program.cpu}-{name}-{case}.smt2"
            queries[file] = digest(script.encode())
            if output is not None:
                (output / file).write_bytes(script.encode())
        return dict(safety_checks=len(self.q.safety), pure_steps=self.engine.steps,
                    stack_bytes=self.peak, queries=queries)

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
            require(s.a is not None and op[1] in self.writable, "invalid global store")
            self.globals[op[1]] = t("ite", s.path, s.a, old)
        elif kind == "half":
            return replace(s, a=t("quot", s.a, "2"))
        elif kind in ("mod2", "mod16"):
            check(s.path, t(">=", s.a, "0"))
            return replace(s, a=t("mod", s.a, "2" if kind == "mod2" else "16"))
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
            require(s is not None, "unreachable task instruction")
            require(s.a != PTR or kind == "save", "row pointer escapes")
            self.depth = parent + 16 + 8*(slots + len(s.stack))
            self.reserve(8)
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
            elif kind == "excluded":
                self.q.obligation(s.path, "false")
                s = None
            elif kind == "return":
                require(not s.stack and s.a is not None, "unbalanced return")
                if parent:
                    result = s.a if result is None else t("ite", s.path, s.a, result)
                else:
                    self.finished.append((s.path, s.a))
                s = None
            elif kind in ("call", "saved_call"):
                s = self.call(s, pc, op, bool(parent))
            else:
                s = self.step(s, op, args)
            if s and kind != "swap":
                s = replace(s, b=None, a=None if kind == "save" else s.a)
        require(not pending and (not parent or result is not None), "incomplete task procedure")
        return result
