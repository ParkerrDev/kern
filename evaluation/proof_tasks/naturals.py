"""Read a Kern nat proof independently and replay its equations in Lean."""
from dataclasses import dataclass
from pathlib import Path
import re

from . import ROOT, canonical, digest, fixtures, replay

EXAMPLE = ROOT.parents[1] / "examples/induction.kn"
BRIDGE = ROOT / "AdditionBridge.lean.inc"
TOKEN = re.compile(r"\s+|#[^\n]*|//[^\n]*|[a-zA-Z_][a-zA-Z_0-9]*|[0-9]+|==|[{}()=,|;]")
NAME = re.compile("[a-zA-Z_][a-zA-Z_0-9]*")


def tokens(source):
    if len(source) > 1 << 20:
        raise ValueError("oversized module")
    start = 0
    while start < len(source):
        match = TOKEN.match(source, start)
        if not match:
            raise ValueError(f"unexpected byte at {start}")
        start = match.end()
        token = match[0]
        if not token.isspace() and not token.startswith(("#","//")):
            yield token


@dataclass(frozen=True)
class Term:
    name: str
    children: tuple | None

    def lean(self, variables):
        if self.children is None:
            if self.name.isdecimal():
                return str(int(self.name))
            if self.name not in variables:
                raise ValueError("unbound symbol")
            return variables[self.name]
        head = "Nat.succ" if self.name == "succ" else "k_" + self.name
        return "(" + " ".join([head, *(t.lean(variables) for t in self.children)]) + ")"


class Translation:
    def __init__(self, source):
        self.input = iter(tokens(source))
        self.current = next(self.input, None)
        self.defs = {}
        self.laws = {}

    def take(self, expected=None):
        token = self.current
        if token is None or (expected is not None and token != expected):
            raise ValueError(f"expected {expected}, got {token}")
        self.current = next(self.input, None)
        return token

    def name(self):
        name = self.take()
        if not NAME.fullmatch(name) or len(name) > 1024:
            raise ValueError("expected identifier")
        return name

    def arguments(self, read):
        self.take("(")
        items = []
        if self.current != ")":
            while True:
                if len(items) == 16:
                    raise ValueError("too many arguments")
                items.append(read())
                if self.current != ",":
                    break
                self.take(",")
        self.take(")")
        return tuple(items)

    def term(self, depth=0, hint=False):
        if depth >= 256:
            raise ValueError("term too deep")
        if not hint and self.current and self.current.isdecimal():
            n = int(self.take())
            if n > 255:
                raise ValueError("literal too large")
            return Term(str(n), None)
        name = self.name()
        if not hint and self.current != "(":
            return Term(name, None)
        args = self.arguments(lambda: self.term(depth+1))
        arity = self.laws.get(name) if hint else (1 if name=="succ" else self.defs.get(name))
        if len(args) != arity:
            raise ValueError("unavailable declaration or wrong arity")
        return Term(name, args)

    def declaration(self):
        kind, name = self.take(), self.name()
        args = self.arguments(self.name)
        if (len(set(args)) != len(args) or name in self.defs or name in self.laws
                or {"prev", "succ"} & {name, *args}):
            raise ValueError("ambiguous binding")
        self.take("=")
        term = self.term()
        env = {a:"v_"+a for a in args}
        params = " (" + " ".join(env.values()) + " : Nat)" if args else ""
        if kind == "law":
            self.take("==")
            right = self.term()
            statement = term.lean(env) + " = " + right.lean(env)
            body = self.proof(env)
            self.laws[name] = len(args)
            return f"theorem k_{name}{params} : {statement} := by\n{body}"
        if kind == "rec" and args:
            self.take("|")
            step = self.term()
            zero = term.lean(env | {args[0]:"0"})
            prev = f"(k_{name} " + " ".join(env.values()) + ")"
            update = step.lean(env | {"prev":prev})
            rest = "".join(", " + env[x] for x in args[1:])
            signature = "Nat → " * len(args) + "Nat"
            body = (f"def k_{name} : {signature}\n  | 0{rest} => {zero}\n"
                    f"  | Nat.succ {env[args[0]]}{rest} => {update}")
        elif kind == "def":
            body = f"def k_{name}{params} : Nat := {term.lean(env)}"
        else:
            raise ValueError("invalid natural definition")
        self.defs[name] = len(args)
        return body

    def proof(self, env):
        axis = None
        if self.current == "by":
            self.take()
            axis = self.name()
            if axis not in env:
                raise ValueError("invalid induction variable")
        hints = []
        if self.current == "using":
            self.take()
            hints.append(self.term(hint=True))
            while self.current == ",":
                self.take()
                hints.append(self.term(hint=True))
        def reduce(variables, step=False):
            rules = ["k_"+d for d in self.defs]
            if step:
                rules.append("ih")
            rules.extend(t.lean(variables) for t in hints)
            return "iterate 32 (all_goals first | rfl" + "".join(f" | rw [{r}]" for r in rules) + ")"
        if axis is None:
            return "  "+reduce(env)
        return (f"  induction {env[axis]} with\n"
                f"  | zero => {reduce(env | {axis:'0'})}\n"
                f"  | succ {env[axis]} ih => {reduce(env, True)}")

    def module(self):
        lines = ["import Tasks", "namespace ProofTasks", "set_option maxHeartbeats 400000"]
        while self.current is not None:
            self.take("nat")
            self.take("{")
            while True:
                lines.append(self.declaration())
                if self.current == ";":
                    self.take()
                if self.current == "}":
                    break
            self.take("}")
        if not self.laws:
            raise ValueError("no laws")
        return "\n".join(lines)+"\n"


def certificate(source):
    translation = Translation(source)
    return translation.module()+BRIDGE.read_text()+"end ProofTasks\n"


def verify(source):
    model, _, rows = fixtures()
    cases = [rows[f"PT-00{i}"][0] for i in range(1,4)]
    audit = replay(model, certificate(source), cases)
    return dict(source_sha256=digest(source.encode()), bridge_sha256=digest(BRIDGE.read_bytes()),
                cases=[{key:r[key] for key in ("id","task","status","recipe_sha256")} for r in cases],
                audit=audit, scored=False)


if __name__ == "__main__":
    print(canonical(verify(EXAMPLE.read_text())).decode())
