"""Translate structural list proofs to Lean and bind their meaning to PT-004 through PT-006."""
import re

from . import ROOT, canonical, digest, fixtures, replay
from .naturals import Translation

EXAMPLE = ROOT.parents[1]/"examples/sequences.kn"
BRIDGE = ROOT/"SequenceBridge.lean.inc"
TOKEN = re.compile(r"\s+|#[^\n]*|//[^\n]*|[a-zA-Z_][a-zA-Z_0-9]*|[0-9]+|==|[{}()=,|;:\[\]>]")
RESERVED = {"prev", "head", "succ", "nil", "cons", "len", "main"}


def tokens(source):
    if len(source.encode()) > 1 << 20:
        raise ValueError("oversized module")
    start = 0
    while start < len(source):
        match = TOKEN.match(source, start)
        if not match:
            raise ValueError(f"unexpected byte at {start}")
        start = match.end()
        word = match[0]
        if not word.isspace() and not word.startswith(("#", "//")):
            yield word


class Lists(Translation):
    """A separate parser for a checked subset. Each expression carries its Lean type."""
    def __init__(self, source):
        self.input = iter(tokens(source))
        self.current = next(self.input, None)
        self.defs = {}
        self.laws = {}

    def letter(self):
        t = self.name()
        if not re.fullmatch("[A-Z]", t):
            raise ValueError("expected a type letter")
        return "T_" + t

    def parameter(self):
        p = self.name()
        self.take(":")
        if self.current == "[":
            self.take()
            tp = "List " + self.letter()
            self.take("]")
        elif self.current == "nat":
            self.take()
            tp = "Nat"
        else:
            tp = self.letter()
            if self.current == ">":
                self.take()
                tp = "(" + tp + " → " + self.letter() + ")"
        return p, tp

    def expr(self, env, depth=0, hint=False):
        if depth >= 256:
            raise ValueError("term too deep")
        if not hint and self.current and self.current.isdecimal():
            n = int(self.take())
            if n > 255:
                raise ValueError("literal too large")
            return str(n), "Nat"
        name = self.name()
        if self.current != "(":
            if hint or name not in env:
                raise ValueError("unbound variable")
            return env[name]
        if name == "nil" and not hint:
            self.take("(")
            tp = self.letter()
            self.take(")")
            return f"(@List.nil {tp})", "List " + tp
        args = self.arguments(lambda: self.expr(env, depth+1))
        types = tuple(tp for _, tp in args)
        op = "k_"+name
        if hint and name in self.laws:
            domain, result = self.laws[name], "Prop"
        elif hint:
            raise ValueError("unknown lemma")
        elif name == "cons" and len(args)==2 and re.fullmatch("T_[A-Z]", types[0]):
            op = "List.cons"
            result = "List " + types[0]
            domain = (types[0],result)
        elif name == "len" and len(args)==1 and types[0].startswith("List "):
            op, domain, result = "List.length", types, "Nat"
        elif name == "succ":
            op, domain, result = "Nat.succ", ("Nat",), "Nat"
        elif name in env and " → " in env[name][1]:
            op, arrow = env[name]
            a, result = arrow[1:-1].split(" → ")
            domain = (a,)
        elif name in self.defs:
            domain, result = self.defs[name]
        else:
            raise ValueError("unknown operation")
        if domain != types:
            raise ValueError("argument types differ")
        return "("+" ".join([op, *(item for item,_ in args)])+")", result

    def proof(self, env):
        axis = None
        if self.current == "by":
            self.take()
            axis = self.name()
            if axis not in env or not env[axis][1].startswith("List "):
                raise ValueError("invalid list axis")
        hints = []
        scope = env.copy()
        if axis:
            scope["head"] = ("vHead",env[axis][1][5:])
        if self.current == "using":
            while True:
                self.take()
                hints.append(self.expr(scope, hint=True)[0])
                if len(hints)>32:
                    raise ValueError("too many lemma instances")
                if self.current != ",":
                    break

        def reduce(branch):
            # Kernel-checked rewriting only. A hint mentioning the fresh
            # element cannot supply an instance for the empty case.
            rules = ["List.length_nil", "List.length_cons"]
            rules += [f"k_{name}.eq_{i}" for name in self.defs for i in (1,2)]
            if branch == "cons":
                rules.append("ih")
            for hint in hints:
                if branch == "nil":
                    if "vHead" in hint:
                        continue
                    var, typ = env[axis]
                    hint = re.sub(r"\b"+var+r"\b", f"(@List.nil {typ[5:]})", hint)
                rules.append(hint)
            return "iterate 32 (all_goals first | rfl" + "".join(f" | rw [{r}]" for r in rules) + ")"

        if axis is None:
            return "  "+reduce(None)
        return (f"  induction {env[axis][0]} with\n"
                f"  | nil => {reduce('nil')}\n"
                f"  | cons vHead {env[axis][0]} ih => {reduce('cons')}")

    def declaration(self):
        kind, name = self.take(), self.name()
        params = self.arguments(self.parameter)
        domain = tuple(t for _,t in params)
        names = {name, *(p for p,_ in params)}
        if len(names) != len(params)+1 or names & (RESERVED | self.defs.keys() | self.laws.keys()):
            raise ValueError("ambiguous binding")
        env = {p:("v_"+p,tp) for p,tp in params}
        self.take("=")
        types = sorted(set(re.findall("T_[A-Z]", " ".join(domain))))
        implicit = " {" + " ".join(types) + " : Type}" if types else ""
        if kind == "law":
            left, a = self.expr(env)
            self.take("==")
            right, b = self.expr(env)
            if a != b:
                raise ValueError("equation types differ")
            body = self.proof(env)
            self.laws[name] = domain
            binders = "".join(f" ({v} : {t})" for v,t in env.values())
            return f"theorem k_{name}{implicit}{binders} : {left} = {right} := by\n{body}"
        if kind != "rec" or not params or not domain[0].startswith("List "):
            raise ValueError("expected structural recursion on a list")
        axis = params[0][0]
        element = domain[0][5:]
        base, result = self.expr(env | {axis:(f"(@List.nil {element})",domain[0])})
        self.take("|")
        previous = "(k_"+name+" "+" ".join(v for v,_ in env.values())+")"
        step, out = self.expr(env | {"prev":(previous,result),"head":("vHead",element)})
        if result != out:
            raise ValueError("branch types differ")
        self.defs[name] = domain, result
        empty_args = "".join(", " + (v if re.search(r"\b"+v+r"\b",base) else "_")
                             for v,_ in list(env.values())[1:])
        sig = " → ".join([*domain,result])
        rest = "".join(", "+env[p][0] for p,_ in params[1:])
        return (f"def k_{name}{implicit} : {sig}\n  | []{empty_args} => {base}\n"
                f"  | vHead :: {env[axis][0]}{rest} => {step}")

    def module(self):
        lines = ["import Tasks", "namespace ProofTasks", "set_option maxHeartbeats 800000"]
        self.take("seq")
        self.take("{")
        while self.current != "}":
            lines.append(self.declaration())
            if self.current == ";":
                self.take()
        self.take("}")
        if self.current is not None or not self.laws:
            raise ValueError("expected one complete sequence proof block")
        return "\n".join(lines)+"\n"


def certificate(source):
    return Lists(source).module()+BRIDGE.read_text()+"end ProofTasks\n"


def verify(source):
    model, _, rows = fixtures()
    cases = [rows[f"PT-00{i}"][0] for i in range(4,7)]
    audit = replay(model, certificate(source), cases)
    return dict(source_sha256=digest(source.encode()), bridge_sha256=digest(BRIDGE.read_bytes()),
                cases=[{key:r[key] for key in ("id","task","status","recipe_sha256")} for r in cases],
                audit=audit, scored=False)


if __name__ == "__main__":
    print(canonical(verify(EXAMPLE.read_text())).decode())
