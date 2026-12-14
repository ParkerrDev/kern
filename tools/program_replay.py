"""Check acyclic native programs against a separate specification using SMT."""
import argparse
from dataclasses import dataclass, replace
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from .module_replay import CPUS, crc32c, require
from .program_decode import MAX_MODULE, decode, signed
from .program_logic import MAX_SPEC, Laws, Query, Specification, num

MAX_STEPS = 32000
REL = {"le": "<=", "lt": "<", "ge": ">=", "gt": ">", "eq": "=", "ne": "distinct"}
BINARY = {"add": "+", "sub": "-", "mul": "*", "min": "imin", "max": "imax", "div": "quot"}


@dataclass(frozen=True)
class State:
    path: str
    slots: tuple
    stack: tuple = ()
    a: str | None = None
    b: str | None = None

    def read(self, op, args):
        kind, i = op
        data = args if kind == "arg" else self.slots
        require(0 <= i < len(data), "invalid operand address")
        value = data[-1-i] if kind == "arg" else data[i]
        require(value is not None, "read before initialization")
        return value


class Execution:
    def __init__(self, program, query):
        self.program, self.q = program, query
        self.steps = 0
        self.visited = set()

    def merge(self, first, second):
        if first is None:
            return second
        require(len(first.stack) == len(second.stack), "inconsistent stack at join")
        t = self.q.term

        def select(x, y):
            if x is None or y is None:
                return None
            return x if x == y else t("ite", second.path, y, x)

        def combine(left, right):
            return tuple(select(x, y) for x, y in zip(left, right, strict=True))

        return State(t("or", first.path, second.path), combine(first.slots, second.slots),
                     combine(first.stack, second.stack), select(first.a, second.a),
                     select(first.b, second.b))

    def run(self, address, args, path):
        """Every edge goes forward within one frame or calls an earlier frame."""
        self.visited.add(address)
        fn = self.program.functions[address]
        s = State(path, (None,) * fn.slots)
        pending = {}
        t = self.q.term
        for pc, op in fn.code.items():
            self.steps += 1
            require(self.steps <= MAX_STEPS, "expanded instruction limit")
            if pc in pending:
                s = self.merge(s, pending.pop(pc))
            require(s is not None, "unreachable instruction")
            kind = op[0]
            if kind in ("jump", "zero", "nonzero"):
                taken = s
                if kind == "jump":
                    s = None
                else:
                    cond = t("=" if kind == "zero" else "distinct", s.a, "0")
                    taken = replace(s, path=t("and", s.path, cond))
                    s = replace(s, path=t("and", s.path, t("not", cond)))
                pending[op[1]] = self.merge(pending.get(op[1]), taken)
            elif kind in ("call", "tail"):
                _, target, n = op
                if kind == "tail":
                    require(n <= len(args) and len(s.stack) == n - 1 and s.a is not None,
                            "invalid tail arguments")
                    return self.run(target, (*s.stack, s.a), s.path)
                require(n <= len(s.stack), "insufficient call arguments")
                value = self.run(target, s.stack[-n:], s.path)
                s = replace(s, a=value, b=None, stack=s.stack[:-n])
            elif kind == "return":
                require(not s.stack and s.a is not None, "invalid result or unbalanced stack")
                return s.a
            else:
                s = self.step(s, op, args)
        raise ValueError("no return")

    def step(self, s, op, args):
        kind = op[0]
        a, b, t = s.a, s.b, self.q.term
        if kind == "lit":
            return replace(s, a=num(op[1]))
        if kind in ("arg", "load"):
            return replace(s, a=s.read(op, args))
        if kind == "replace":
            x, v = s.read(op[1], args), num(op[3])
            return replace(s, a=t("ite", t("=", x, num(op[2])), v, x), b=v)
        if kind == "middle":
            require(b is not None, "undefined second operand")
            return replace(s, a=b)
        if kind in ("swap", "pop"):
            require(s.stack, "empty operand stack")
            return replace(s, a=s.stack[-1], b=a if kind == "swap" else b, stack=s.stack[:-1])
        require(a is not None, "undefined accumulator")
        if kind == "save":
            return replace(s, stack=(*s.stack, a))
        if kind == "store":
            i = op[1]
            require(0 <= i < len(s.slots), "store outside frame")
            return replace(s, slots=(*s.slots[:i], a, *s.slots[i+1:]))
        if kind in ("index", "table"):
            if kind == "table":
                items = list(map(num, op[1]))
                # x86 uses RCX for the table address. Its value cannot
                # be reused as a mathematical operand after this load.
                if self.program.cpu == "x86_64":
                    s = replace(s, b=None)
            else:
                _, n, base = op
                require(0 < n <= base+1 <= len(s.slots), "array outside frame")
                items = [s.read(("load", base-i), args) for i in range(n)]
            self.q.obligation(s.path, t("and", t("<=", "0", a), t("<", a, num(len(items)))))
            value = items[0]
            for i, item in enumerate(items[1:], 1):
                value = t("ite", t("=", a, num(i)), item, value)
            return replace(s, a=value)
        if kind == "compare":
            return replace(s, a=t("bit", t(REL[op[1]], a, b)))
        if kind == "not":
            self.q.obligation(s.path, t("or", t("=", a, "0"), t("=", a, "1")))
            return replace(s, a=t("-", "1", a))
        if kind == "rem":
            self.q.obligation(s.path, t("distinct", b, "0"))
            quotient = t("quot", a, b)
            self.q.obligation(s.path, t("fits", quotient))
            value = t("-", a, t("*", b, quotient))
        elif kind in BINARY:
            if kind == "div":
                self.q.obligation(s.path, t("distinct", b, "0"))
            value = t(BINARY[kind], a, b)
        elif kind == "neg":
            value = t("-", a)
        elif kind in ("inc", "dec", "twice"):
            value = t("-" if kind == "dec" else "+", a, a if kind == "twice" else "1")
        else:
            raise ValueError(f"unsupported instruction {kind}")
        self.q.obligation(s.path, t("fits", value))
        return replace(s, a=value)


def translate(image, source):
    rule = Specification(source)
    program = decode(image, len(rule.names))
    q = Query(len(rule.names))
    machine = Execution(program, q)
    result = machine.run(program.entry, tuple(q.names), "true")
    q.lines.append(f"(define-fun answer () Int {result})")
    valid = rule.predicate(q, "answer")
    alternate = rule.predicate(q, "other")
    only = q.term("=>", alternate, q.term("=", "other", "answer"))
    checks = {"safety": q.term("and", "true", *q.safety), "result": valid, "unique": only}
    # The result check first proves that the actual answer satisfies the
    # rule for every input. Reuse that fact when excluding a second answer.
    scripts = {name: q.script(expr, valid if name == "unique" else None)
               for name, expr in checks.items()}
    return program, machine, scripts


MAX_ELF = MAX_MODULE + 1024


def linux(image, module, program):
    """Match the complete code segment and the stub's argument and call fixups."""
    require(176 < len(image) <= MAX_ELF and image[:6] == b"\x7fELF\x02\x01" and
            image[18:20] == module[4:6], "unexpected Linux target")
    require(crc32c(image[:-4]) == int.from_bytes(image[-4:], "little"), "Linux checksum mismatch")
    entry = int.from_bytes(image[24:32], "little")
    body = module[32:-8]
    end = 176 + len(body)
    require(image[176:end] == body, "Linux code differs from module")
    main = 176 + program.entry - 32
    if program.cpu == "aarch64":
        require(entry == end + 8 and image[end:entry] == module[8:12] + main.to_bytes(4, "little"),
                "unexpected ARM entry metadata")
    else:
        require(entry == end, "unexpected x86 entry")
        stub = image[entry:]
        require(len(stub) >= 252 and stub[136:142] == b"\x41\xba" + module[8:12],
                "unexpected x86 argument count")
        rel = signed(int.from_bytes(stub[248:252], "little"), 32)
        require(stub[247] == 0xe8 and entry + 252 + rel == main, "unexpected x86 main call")


def solver_path():
    local = Path(__file__).resolve().parents[1] / ".venv/bin/z3"
    solver = str(local) if local.is_file() else shutil.which("z3")
    require(solver, "Z3 required for program replay")
    return solver


class Counterexample(ValueError):
    def __init__(self, case, model):
        super().__init__(f"counterexample to {case}")
        self.model = model


def solve(solver, query, case, names):
    def run(command):
        proc = subprocess.run([solver, "-in", "-memory:1024"], input=command, text=True,
                              capture_output=True, timeout=20)
        require(proc.returncode == 0 and not proc.stderr,
                "solver rejected query " + (proc.stderr + proc.stdout)[:240])
        return proc.stdout.strip()

    outcome = run(query)
    if case.startswith("domain-"):
        require(outcome == "sat", f"empty or inconclusive {case}")
        return
    if outcome == "sat":
        variables = [*names, "other"]
        if case != "safety" and not case.startswith(("law-", "never-")):
            variables.append("answer")
        reply = run(query + f"(get-value ({' '.join(variables)}))\n")
        values = re.findall(r"\((arg[0-9]+|answer|other)\s+(\d+|\(- \d+\))\)", reply)
        model = {name: int(x) if x.isdigit() else -int(x[3:-1]) for name, x in values}
        require(set(model) == set(variables), "incomplete counterexample")
        if case != "unique":
            del model["other"]
        raise Counterexample(case, model)
    require(outcome == "unsat", f"inconclusive solver result for {case}")


def digest(data):
    return sha256(data).hexdigest()


def verify(source, images, target=None, output=None, *, linux_images=None, laws=None):
    require(1 <= len(images) <= 8, "expected one to eight modules")
    require(linux_images is None or len(linux_images) == len(images), "one Linux image per module")
    solver = solver_path()
    files, records = {}, []
    for index, image in enumerate(images):
        program, machine, queries = translate(image, source)
        require(target in (None, program.cpu), "wrong target")
        record = dict(cpu=program.cpu, sha256=digest(image), functions=len(program.functions),
                      reachable=len(machine.visited), steps=machine.steps,
                      safety_checks=len(machine.q.safety), stack_budget=program.budget, queries={})
        if linux_images is not None:
            linux(linux_images[index], image, program)
            record["linux_sha256"] = digest(linux_images[index])

        def check(case, query, names):
            solve(solver, query, case, names)
            filename = f"{index}-{program.cpu}-{case}.smt2"
            files[filename] = query.encode()
            record["queries"][filename] = digest(files[filename])

        for case, query in queries.items():
            check(case, query, machine.q.names)
        if laws is not None:
            claims = Laws(laws, len(machine.q.names))
            for case, query, names in claims.queries(program, Execution):
                check(case, query, names)
        records.append(record)
    report = dict(verified=True, scope="acyclic KPM1 entry under the integer instruction model",
                  solver="Z3", spec_sha256=digest(source), modules=records)
    if laws is not None:
        report["laws_sha256"] = digest(laws)
    if output is not None:
        output.mkdir()
        for name, data in files.items():
            (output / name).write_bytes(data)
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def read(path, limit):
    with path.open("rb") as stream:
        return stream.read(limit + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", type=Path, nargs="+")
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--laws", type=Path, help="also check law and never claims on main")
    parser.add_argument("--target", choices=CPUS.values())
    parser.add_argument("--linux-image", type=Path, action="append",
                        help="check direct images in module order")
    parser.add_argument("--queries", type=Path, help="save the checked SMT queries in a new directory")
    args = parser.parse_args()
    try:
        require(len(args.modules) <= 8, "too many modules")
        direct = None
        if args.linux_image:
            require(len(args.linux_image) == len(args.modules), "one Linux image per module")
            direct = [read(path, MAX_ELF) for path in args.linux_image]
        report = verify(read(args.spec, MAX_SPEC), [read(p, MAX_MODULE) for p in args.modules],
                        args.target, args.queries, linux_images=direct,
                        laws=read(args.laws, MAX_SPEC) if args.laws else None)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        report = {"verified": False, "error": str(exc)}
        if isinstance(exc, Counterexample):
            report["model"] = exc.model
        print(json.dumps(report), file=sys.stderr)
        return 1
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
