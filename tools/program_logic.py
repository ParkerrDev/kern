"""Build mathematical integer queries from the independent rule and native operations."""
import re

from . import module_replay as word
from .module_replay import require

PRELUDE = """(set-logic QF_NIA)
(define-fun fits ((x Int)) Bool (and (<= (- 9223372036854775808) x) (< x 9223372036854775808)))
(define-fun mag ((x Int)) Int (ite (< x 0) (- x) x))
(define-fun quot ((x Int) (y Int)) Int
 (let ((z (div (mag x) (mag y)))) (ite (= (< x 0) (< y 0)) z (- z))))
(define-fun imin ((x Int) (y Int)) Int (ite (<= x y) x y))
(define-fun imax ((x Int) (y Int)) Int (ite (>= x y) x y))
(define-fun bit ((b Bool)) Int (ite b 1 0))
"""
BOOL = {"<", "<=", ">", ">=", "=", "distinct", "and", "or", "not", "=>", "fits"}
PRECEDENCE = {"||": 1, "&&": 2, "==": 3, "!=": 3, "<": 4, ">": 4, "<=": 4, ">=": 4,
              "+": 5, "-": 5, "*": 6, "/": 6, "%": 6}
OP = {"||": "or", "&&": "and", "==": "=", "!=": "distinct", "/": "quot"}
TOKEN = re.compile(r"[ \r\n\t]*([A-Za-z_][A-Za-z_0-9]*|[0-9]+|==|!=|<=|>=|&&|\|\||[(){};,=<>+*/%!-])")
MAX_TERMS = 24000
MAX_SPEC = 8192


def num(x):
    return str(x) if x >= 0 else f"(- {-x})"


class Query:
    def __init__(self, arity):
        self.names = [f"arg{i}" for i in range(arity)]
        self.lines = [PRELUDE]
        self.terms = {}
        self.safety = []
        self.booleans = {'true', 'false'}
        for name in [*self.names, "other"]:
            self.lines.append(f"(declare-const {name} Int)\n(assert (fits {name}))")

    def term(self, op, *args, boolean=False):
        require(None not in args, "read of an undefined register or slot")
        sort = "Bool" if op in BOOL or boolean else "Int"
        key = (op, sort, args)
        if key not in self.terms:
            require(len(self.terms) < MAX_TERMS, "symbolic expression limit")
            ref = f"t{len(self.terms)}"
            self.lines.append(f"(define-fun {ref} () {sort} ({op} {' '.join(args)}))")
            self.terms[key] = ref
            if sort == "Bool":
                self.booleans.add(ref)
        return self.terms[key]

    def obligation(self, active, condition):
        self.safety.append(self.term("=>", active, condition))

    def script(self, condition, premise=None):
        assumptions = [f"(assert {premise})"] if premise else []
        return "\n".join([*self.lines, *assumptions, f"(assert (not {condition}))", "(check-sat)", ""])


class Expressions:
    def tokenize(self, text, pos=0):
        self.pos = 0
        self.tokens = []
        while pos < len(text):
            m = TOKEN.match(text, pos)
            require(m, f"unexpected specification token at {pos}")
            self.tokens.append(m[1])
            pos = m.end()
        require(len(self.tokens) <= 3072, "too many specification tokens")

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self, expect=None):
        token = self.peek()
        require(token is not None and (expect is None or expect == token),
                f"expected {expect or 'expression'} at token {self.pos}")
        self.pos += 1
        return token

    def block(self, active, depth):
        self.take("{")
        outer = self.scope
        self.scope = outer.copy()
        while self.peek() == "let":
            self.take()
            name = self.take()
            require(re.fullmatch(word.IDENT, name.encode()) and
                    name.encode() not in word.RESERVED and name not in self.scope and name != "main",
                    "expected a fresh name")
            self.take("=")
            self.scope[name] = self.expression(active, 1, depth)
            self.take(";")
        value = self.expression(active, 1, depth)
        self.take("}")
        self.scope = outer
        return value

    def expression(self, active, minimum=1, depth=0):
        require(depth <= word.MAX_DEPTH, "specification nesting limit")
        t = self.q.term
        x = self.atom(active, depth + 1)
        while (prec := PRECEDENCE.get(self.peek(), 0)) >= minimum:
            op = self.take()
            if prec == 4:
                # Each subsequent comparison reuses the previous right side.
                previous, result, path = x, "true", active
                while True:
                    y = self.expression(path, 5, depth + 1)
                    result = t("and", result, t(op, previous, y))
                    if PRECEDENCE.get(self.peek()) != 4:
                        break
                    previous, op, path = y, self.take(), t("and", active, result)
                x = result
                continue
            path = active
            if op in ("&&", "||"):
                path = t("and", active, x if op == "&&" else t("not", x))
            y = self.expression(path, prec + 1, depth + 1)
            if op in ("/", "%"):
                self.q.obligation(active, t("distinct", y, "0"))
            if op == "%":
                x = t("-", x, t("*", y, t("quot", x, y)))
            else:
                x = t(OP.get(op, op), x, y)
        return x

    def atom(self, active, depth):
        s, t = self.take(), self.q.term
        if s in self.scope:
            return self.scope[s]
        if s in ("true", "false"):
            return s
        if s.isdigit() or (s == "-" and (self.peek() or "").isdigit()):
            value = -int(self.take()) if s == "-" else int(s)
            require(-word.LIMIT <= value < word.LIMIT, "literal outside i64")
            return num(value)
        if s in ("!", "-"):
            return t("not" if s == "!" else "-", self.expression(active, 7, depth))
        if s == "if":
            test = self.expression(active, 1, depth)
            yes = self.block(t("and", active, test), depth)
            self.take("else")
            no = self.block(t("and", active, t("not", test)), depth)
            return t("ite", test, yes, no, boolean=yes in self.q.booleans)
        require(s in ("(", "int", "min", "max", "clamp"), "unsupported expression")
        if s != "(":
            self.take("(")
        x = self.expression(active, 1, depth)
        if s in ("min", "max", "clamp"):
            self.take(",")
            y = self.expression(active, 1, depth)
            if s == "clamp":
                self.take(",")
                z = self.expression(active, 1, depth)
                self.q.obligation(active, t("<=", y, z))
                x = t("imax", y, t("imin", x, z))
            else:
                x = t("i" + s, x, y)
        self.take(")")
        return t("bit", x) if s == "int" else x


class Specification(Expressions):
    """Parse the rule independently, including validity outside the screen."""

    def __init__(self, source):
        require(len(source) <= MAX_SPEC, "specification too large")
        header = word.Reader(re.sub(rb"#[^\n]*", b" ", source))
        self.names = [name.decode("ascii") for name in header.names]
        text = header.source.decode("ascii")
        pos = header.pos
        self.tokenize(text, pos)

    def predicate(self, query, result):
        self.pos, self.q = 0, query
        self.scope = dict(zip(self.names, query.names, strict=True), out=result)
        if self.peek() == "{":
            value = self.block("true", 1)
        else:
            value = self.expression("true")
        require(self.peek() is None, "trailing specification input")
        return value


class Laws(Expressions):
    """Translate independent claims by evaluating each main call on the decoded program."""

    def __init__(self, source, arity):
        require(len(source) <= MAX_SPEC, "law file too large")
        text = re.sub(rb"#[^\n]*", b" ", source).rstrip(b" \r\n\t")
        self.tokenize(text.decode("ascii"))
        self.arity = arity

    def name(self, used):
        name = self.take()
        require(re.fullmatch(word.IDENT, name.encode()) and len(name) <= 64 and
                name.encode() not in word.RESERVED and name != "main" and name not in used,
                "expected a fresh law name or parameter")
        return name

    def atom(self, active, depth):
        if self.peek() != "main":
            return super().atom(active, depth)
        self.take()
        self.take("(")
        args = []
        for i in range(self.arity):
            if i:
                self.take(",")
            arg = self.expression(active, 1, depth)
            self.q.obligation(active, self.q.term("fits", arg))
            args.append(arg)
        self.take(")")
        return self.machine.run(self.machine.program.entry, tuple(args), active)

    def queries(self, program, execute):
        seen = set()
        while self.peek():
            kind = self.take()
            require(kind in ("law", "never") and len(seen) < 16, "expected up to 16 laws")
            name = self.name(seen)
            seen.add(name)
            self.take("(")
            params = []
            if self.peek() != ")":
                while True:
                    require(len(params) < word.MAX_ARGS, "too many law parameters")
                    params.append(self.name(params))
                    if self.peek() != ",":
                        break
                    self.take()
            self.take(")")
            self.q = q = Query(len(params))
            self.scope = dict(zip(params, q.names, strict=True))
            self.machine = execute(program, q)
            active = "true"
            if self.peek() == "req":
                self.take()
                active = self.expression("true")
                yield "domain-" + name, q.script(q.term("not", active)), q.names
            self.take("=")
            value = self.block(active, 1) if self.peek() == "{" else self.expression(active)
            require(self.machine.visited, "law must call main")
            claim = q.term("not", value) if kind == "never" else value
            goal = q.term("and", *q.safety, q.term("=>", active, claim))
            yield kind + "-" + name, q.script(goal), q.names
        require(seen, "empty law file")
