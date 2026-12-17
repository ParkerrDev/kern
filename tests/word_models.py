"""Compare default proofs and their counterexamples with native bit-vector queries."""
import itertools
import json
import operator
import random
import re
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from word_proofs import EX, LIMIT, LOCAL, OPS, PORTS, ROOT, invoke

MODEL = re.compile(r"\(define-fun v_(\w+) \(\) Int (?:\(- (\d+)\)|(\d+))\)")
NAMES = ("x", "y", "z")
FULL = 2*LIMIT-1


@dataclass(frozen=True)
class Term:
    code: str
    bv: str


def literal(value):
    return Term(str(value), f"#x{value & FULL:016x}")


def term(op, *inputs):
    code = ",".join(t.code for t in inputs)
    args = " ".join(t.bv for t in inputs)
    names = {"bit": "bvand", "bor": "bvor", "bxor": "bvxor", "bnot": "bvnot"}
    return Term(f"{op}({code})", f"({names[op]} {args})")


def generated():
    rng = random.Random(67903)
    x, y, z = [Term(key, key) for key in NAMES]

    def circuit(depth):
        if not depth:
            return rng.choice([x, y, z, literal(rng.randrange(-LIMIT, LIMIT))])
        op = rng.choice(["bit", "bor", "bxor", "bnot"])
        return term(op, *(circuit(depth-1) for _ in range(1 if op == "bnot" else 2)))

    for i in range(192):
        # Give the precondition a model. The forced bits need not coincide
        # with any literal, its neighbors or any small signed integer.
        mask = rng.randrange(-LIMIT, LIMIT)
        value = rng.randrange(-LIMIT, LIMIT) & mask
        req = term("bit", x, literal(mask))
        a = circuit(2)
        b = circuit(2)
        bit = literal(1 << (i % 64) if i % 64 != 63 else -LIMIT)
        lhs, rhs = [
            (term("bxor", a, b), term("bxor", b, a)),
            (term("bor", a, b), term("bit", a, b)),
            (a, term("bxor", a, bit)),
            (term("bit", x, literal(mask)), literal(value)),
            (term("bxor", x, y), z),
            (term("bnot", term("bit", a, b)), term("bor", term("bnot", a), term("bnot", b))),
        ][i % 6]
        kind = "law" if i//6 % 2 else "never"
        op = "==" if i//12 % 2 else "!="
        source = (f"{kind} test(x,y,z) req {req.code}=={value} && bit(y,255)==10 && bit(z,15)==7"
                  f" = {lhs.code}{op}{rhs.code}\n")
        refute = "distinct" if (op == "==") == (kind == "law") else "="
        claim = (f"(assert (= {req.bv} {literal(value).bv}))\n"
                 "(assert (= (bvand y (_ bv255 64)) (_ bv10 64)))\n"
                 "(assert (= (bvand z (_ bv15 64)) (_ bv7 64)))\n"
                 f"(assert ({refute} {lhs.bv} {rhs.bv}))\n")
        yield source, claim, "E34" if kind == "law" else "E35"


def guarded():
    rng = random.Random(10394)
    # Force x and y to agree except at one position. Their inequality
    # forces that position to differ. A mask can keep it or discard it.
    for i in range(64):
        bit = 1 << i if i < 63 else -LIMIT
        same = f"bit(x,{~bit})==bit(y,{~bit})"
        bv = literal(~bit).bv
        req = f"{same} && x!=y" if i % 2 else f"x!=y && {same}"
        claim = (f"(assert (= (bvand x {bv}) (bvand y {bv})))\n"
                 "(assert (distinct x y))\n")
        base = rng.randrange(-LIMIT, LIMIT) & ~bit
        for mask in (base, base | bit):
            kind, op, code = ("law", "!=", "E34") if i % 4 < 2 else ("never", "==", "E35")
            source = (f"{kind} test(x,y,z) req {req} = "
                      f"bit(bxor(x,z),{mask}){op}bit(bxor(y,z),{mask})\n")
            m = literal(mask).bv
            query = f"(assert (= (bvand (bvxor x z) {m}) (bvand (bvxor y z) {m})))\n"
            yield source, claim + query, code


def paired():
    # If the only two witnesses share a position, the same assignment
    # must satisfy both. If one mask has another bit it can move there.
    for i in range(64):
        a = 1 << i if i < 63 else -LIMIT
        b = 1 << (i + 1) if i < 62 else (-LIMIT if i == 62 else 1)
        for left, right, flip in ((a, a, True), (a, a, False),
                                  (a | b, a, True), (a, a | b, True)):
            x, y = f"bit(x,{left})", f"bit(y,{right})"
            g = f"{x}!=0" if i % 2 else f"!({x}==0)"
            h = f"{y}!=0" if i % 4 < 2 else f"!({y}==0)"
            req = f"{g} && ({h} && z==0)" if i % 2 else f"({g} && z==0) && {h}"
            rhs = "bnot(y)" if flip else "y"
            kind, op, error = ("law", "!=", "E34") if i % 8 < 4 else ("never", "==", "E35")
            src = f"{kind} pair(x,y,z) req {req} = bxor(x,z){op}{rhs}\n"
            query = (f"(assert (distinct (bvand x {literal(left).bv}) (_ bv0 64)))\n"
                     f"(assert (distinct (bvand y {literal(right).bv}) (_ bv0 64)))\n"
                     "(assert (= z (_ bv0 64)))\n"
                     f"(assert (= (bvxor x z) {'(bvnot y)' if flip else 'y'}))\n")
            yield src, query, error


def nested():
    # Computing the second guard can emit a conditional fits query.
    # Changing the order must preserve both proofs and counterexamples.
    for i in range(64):
        a = (3 << i | 3 >> (64-i)) & FULL
        b = (5 << i | 5 >> (64-i)) & FULL
        a, b = (m if m < LIMIT else m - FULL - 1 for m in (a, b))
        left, right = f"bit(x,{a})!=0", f"bit(bxor(x,y),{b})!={b}"
        for first, second in ((left, right), (right, left)):
            for goal in (a, 0):
                src = (f"law nested(x,y,z) req {first} && {second} && z==0"
                       f" = bit(x,{goal})!=0\n")
                am, bm, gm = (literal(m).bv for m in (a, b, goal))
                query = (f"(assert (distinct (bvand x {am}) (_ bv0 64)))\n"
                         f"(assert (distinct (bvand (bvxor x y) {bm}) {bm}))\n"
                         "(assert (= z (_ bv0 64)))\n"
                         f"(assert (= (bvand x {gm}) (_ bv0 64)))\n")
                yield src, query, "E34"


def guarded_equalities():
    # A counterexample needs the first guard, possibly the second,
    # and a failed equality. They may need one, two or three rows at
    # distinct positions. Rotate through the sign bit in every case.
    x, y, z = [Term(key, key) for key in NAMES]
    for i in range(64):
        def digit(j):
            m = 1 << ((i+j) % 64)
            return m if m < LIMIT else -LIMIT

        def masked(value, mask):
            return term("bit", value, literal(mask))

        a, b, c = (digit(j) for j in range(3))
        lo, hi, next_y = masked(x, a), masked(y, a), masked(y, b)
        diff = masked(term("bxor", x, y), a)
        union = masked(term("bor", x, y), a | b)
        for index, (guards, lhs, rhs) in enumerate((
            ([(lo, 0)], lo, a),
            ([(lo, 0)], masked(x, b), 0),
            ([(lo, 0), (hi, 0)], diff, 0),
            ([(masked(x, a | b), 0), (hi, 0)], diff, 0),
            ([(lo, 0), (hi, 0)], masked(term("bit", x, y), a), 0),
            ([(lo, 0), (next_y, 0)], union, a | b),
            ([(lo, 0), (next_y, 0)], masked(x, c), 0),
            ([(masked(x, a | b), a), (masked(x, a | b), b)], masked(x, a | b), a | b),
        )):
            if i % 2:
                guards.reverse()
            req, query = [], []
            for j, (expr, value) in enumerate(guards):
                req.append(f"{expr.code}!={value}" if (i+j) % 3 else f"!({expr.code}=={value})")
                query.append(f"(assert (distinct {expr.bv} {literal(value).bv}))")
            if index in (0, 1, 7):
                req.append("y==z")
                query.append("(assert (= y z))")
            req.append("z==0")
            query.append("(assert (= z (_ bv0 64)))")
            kind, op, error = ("law", "==", "E34") if (i+index) % 2 else ("never", "!=", "E35")
            source = f"{kind} test(x,y,z) req {' && '.join(req)} = {lhs.code}{op}{rhs}\n"
            query.append(f"(assert (distinct {lhs.bv} {literal(rhs).bv}))")
            yield source, "\n".join(query)+"\n", error


def many_guards():
    # Three forced bits in x, y and z collide at the same position.
    # Let one of the three move to another bit. Additional guards must
    # be witnessed at separate positions including, in turn, bit 63.
    x, y, z = [Term(key, key) for key in NAMES]
    for i in range(64):
        bits = [1 << ((i+j) % 64) for j in range(5)]
        a, b, *others = [v if v < LIMIT else -LIMIT for v in bits]

        def masked(value, mask):
            return term("bit", value, literal(mask))

        goal = masked(term("bit", x, term("bit", y, z)), a)
        for count in range(3, 7):
            for flexible in (False, True):
                guards = [masked(x, a | b if flexible else a), masked(y, a), masked(z, a)]
                guards.extend(masked(x, bit) for bit in others[:count-3])
                if i % 2:
                    guards.reverse()
                premise = " && ".join(f"!({g.code}==0)" if (i+j) % 3 else f"{g.code}!=0"
                                      for j, g in enumerate(guards))
                req = "".join(f"(assert (distinct {g.bv} (_ bv0 64)))\n" for g in guards)
                for equality in ((False, True) if count < 6 else (False,)):
                    kind, error = ("law", "E34") if (i+count) % 2 else ("never", "E35")
                    op = "==" if equality == (kind == "law") else "!="
                    rhs = literal(a if equality else 0)
                    refute = "distinct" if equality else "="
                    source = f"{kind} test(x,y,z) req {premise} = {goal.code}{op}{rhs.code}\n"
                    query = f"(assert ({refute} {goal.bv} {rhs.bv}))\n"
                    yield source, req + query, error


RELATIONS = {"<": "bvslt", "<=": "bvsle", ">": "bvsgt", ">=": "bvsge",
             "==": "=", "!=": "distinct"}


def signed_case(guards, goal, never):
    def code(atom):
        a, op, b = atom
        return a.code + op + b.code

    def bv(atom):
        a, op, b = atom
        return f"({RELATIONS[op]} {a.bv} {b.bv})"

    kind, error = ("never", "E35") if never else ("law", "E34")
    req = " && ".join(map(code, guards))
    query = "".join(f"(assert {bv(g)})\n" for g in guards)
    opposite = bv(goal) if never else f"(not {bv(goal)})"
    requirement = f" req {req}" if guards else ""
    source = f"{kind} test(x,y,z){requirement} = {code(goal)}\n"
    return source, query + f"(assert {opposite})\n", error


def signed_positions():
    # The highest differing bit determines order. All lower bits oppose
    # it. Above it, z changes both operands without changing their order.
    x, y, z = [Term(k, k) for k in NAMES]
    for i in range(64):
        bit = 1 << i if i < 63 else -LIMIT
        low = (1 << i) - 1
        mask = bit | low
        high = literal(~mask)
        shared = term("bit", z, high)
        lhs, rhs = term("bxor", x, shared), term("bxor", y, shared)
        guards = [(term("bit", x, high), "==", term("bit", y, high)),
                  (term("bit", x, literal(mask)), "==", literal(bit)),
                  (term("bit", y, literal(mask)), "==", literal(low))]
        for op in ("<", "<=", ">", ">="):
            for never in (False, True):
                yield signed_case(guards, (lhs, op, rhs), never)


def signed_chains():
    x, y, z = [Term(k, k) for k in NAMES]
    for i in range(64):
        bit = literal(1 << i if i < 63 else -LIMIT)
        a = term("bxor", x, bit)
        b = term("bor", y, bit)
        c = term("bxor", z, bit)
        for left, right in itertools.product(("<", "<="), repeat=2):
            guards = [(a, left, b), (b, right, c)]
            for op in ("<", "<=", "==", "!="):
                yield signed_case(guards, (a, op, c), (i % 2) == 1)


def signed_mixed():
    # Select guards that hold at a known triple. Results still come from
    # independent 64-bit solver queries, including the re-bound witnesses.
    rng = random.Random(72915)
    for i in range(384):
        def value():
            return rng.choice([-LIMIT, -1, 0, 1, LIMIT-1, rng.randrange(-LIMIT, LIMIT)])

        pool = [(Term(k, k), value()) for k in NAMES]
        for _ in range(5):
            v = value()
            pool.append((literal(v), v))
        for _ in range(8):
            (a, u), (b, v) = rng.sample(pool, 2)
            op = rng.choice(("bit", "bor", "bxor"))
            pool.append((term(op, a, b), {"bit": u & v, "bor": u | v, "bxor": u ^ v}[op]))
        # Include all three inputs even when the random terms omit one.
        guards = [(term("bit", a, literal(0)), "==", literal(0)) for a, _ in pool[:3]]
        for _ in range(1+i%5):
            (a, u), (b, v) = rng.sample(pool, 2)
            ops = ["<", "<=", "!="] if u < v else [">", ">=", "!="] if u > v else ["==", "<=", ">="]
            guards.append((a, rng.choice(ops), b))
        (a, _), (b, _) = rng.sample(pool, 2)
        # Keep the comparison in the transcript even for literal operands.
        a = term("bxor", a, literal(0))
        yield signed_case(guards, (a, rng.choice(("<", "<=", ">", ">=")), b), i % 2 == 0)


def signed_extrema():
    # The reference uses signed bit-vector comparisons and an ITE over
    # whole values. Bitwise AND and OR would select the wrong low bits.
    def select(op, a, b):
        cmp = "bvslt" if op == "min" else "bvsgt"
        return Term(f"{op}({a.code},{b.code})",
                    f"(ite ({cmp} {a.bv} {b.bv}) {a.bv} {b.bv})")

    x, y, z = [Term(k, k) for k in NAMES]
    for i in range(64):
        bit = literal(1 << i if i < 63 else -LIMIT)
        high = literal(0 if i == 63 else ~((1 << (i+1)) - 1))
        guards = [(term("bit", x, high), "==", term("bit", y, high)),
                  (term("bit", x, bit), "==", bit),
                  (term("bit", y, bit), "==", literal(0))]
        a = term("bxor", x, bit)
        for op, other, weak, strict in (("min", "max", "<=", "<"),
                                         ("max", "min", ">=", ">")):
            # Force each possible highest difference. The sign bit
            # reverses which argument the operation must select.
            masked = term("bxor", select(op, x, y), z)
            for arg in (x, y):
                for never in (False, True):
                    yield signed_case(guards, (masked, "==", term("bxor", arg, z)), never)
            inner = select(other, a, y)
            outer = select(op, inner, z)
            for rel in (weak, strict):
                yield signed_case([], (outer, rel, z), False)
                yield signed_case([(inner, weak, z)], (a, rel, z), False)


def signed_conditionals():
    def choose(a, op, b, yes, no):
        code = f"(if {a.code}{op}{b.code} {{ {yes.code} }} else {{ {no.code} }})"
        return Term(code, f"(ite ({RELATIONS[op]} {a.bv} {b.bv}) {yes.bv} {no.bv})")

    x, y, z = (Term(k, k) for k in NAMES)
    zero = literal(0)
    for i in range(64):
        mask = literal(1 << i if i < 63 else -LIMIT)
        flag = term("bit", x, mask)
        flipped = term("bxor", y, mask)
        picked = choose(flag, "==", zero, flipped, y)
        for fixed, arg, never in itertools.product((zero, mask), (y, flipped), (False, True)):
            goal = (term("bxor", picked, z), "==", term("bxor", arg, z))
            yield signed_case([(flag, "==", fixed)], goal, never)
        # Exchange operands and arms, complementing the comparison.
        value = term("bxor", x, mask)
        other = term("bnot", z)
        for op, opposite in (("<", "<="), ("<=", "<"), (">", ">="),
                             (">=", ">"), ("==", "!="), ("!=", "==")):
            left = choose(value, op, y, z, other)
            right = choose(y, opposite, value, other, z)
            for relation in ("==", "!="):
                yield signed_case([], (left, relation, right), False)
        # The false arm of a conjunction can be reached two ways.
        both = Term(f"(if x>=0 && {flag.code}==0 {{ y }} else {{ z }})",
                    f"(ite (and (bvsge x {zero.bv}) (= {flag.bv} {zero.bv})) y z)")
        nested = choose(x, "<", zero, z, choose(flag, "!=", zero, z, y))
        for never in (False, True):
            yield signed_case([], (both, "==", nested), never)


def boolean_cases():
    # Rotate independent predicates through every bit, including the
    # sign bit. Use whole formulas for both arms in the BV oracle.
    for i in range(64):
        m = literal(1 << i if i < 63 else -LIMIT)
        zero = literal(0).bv
        p = Term(f"bit(x,{m.code})!=0", f"(distinct (bvand x {m.bv}) {zero})")
        q = Term(f"bit(y,{m.code})==0", f"(= (bvand y {m.bv}) {zero})")
        r = Term("z<0", f"(bvslt z {zero})")
        left = Term(f"({p.code} || {q.code})", f"(or {p.bv} {q.bv})")
        right = Term(f"(if {r.code} {{ {p.code} }} else {{ {q.code} }})",
                     f"(ite {r.bv} {p.bv} {q.bv})")
        same = Term(f"(({r.code} && {p.code}) || (z>=0 && {q.code}))",
                    f"(or (and {r.bv} {p.bv}) (and (bvsge z {zero}) {q.bv}))")
        for never in (False, True):
            for op in ("==", "!="):
                yield signed_case([], (right, op, same), never)
                yield signed_case([], (left, op, right), never)
            # Only the right alternative can refute this implication.
            for last in (q, r):
                goal = f"if {p.code} {{ {p.code} || {r.code} }} else {{ {last.code} }}"
                expr = f"(ite {p.bv} (or {p.bv} {r.bv}) {last.bv})"
                kind, error = ("never", "E35") if never else ("law", "E34")
                source = f"{kind} test(x,y,z) req {left.code} = {goal}\n"
                refute = expr if never else f"(not {expr})"
                yield source, f"(assert {left.bv})\n(assert {refute})\n", error


def signed_calls():
    # Three separate calls, with a different short-circuit guard on each.
    # Flip a bit in exactly one upper bound, or leave all three intact.
    prefix = ("fn meet(a,b) req a>=0 && b>=0 = bit(a,b)\n"
              "law bounds(x,y,z) req x>=0 && y>=0 && z>=0 = ")
    inputs = "".join(f"(assert (bvsge {x} {literal(0).bv}))\n" for x in NAMES)
    for i in range(64):
        bit = literal(1 << i if i < 63 else -LIMIT)
        for fail in (None, "x", "y", "z"):
            parts, claims = [], []
            for x, y in (("x", "y"), ("y", "z"), ("z", "x")):
                mask = bit if x == fail else literal(0)
                parts.append(f"meet({x},{y})<=bxor({x},{mask.code})")
                claims.append(f"(bvsle (bvand {x} {y}) (bvxor {x} {mask.bv}))")
            a, b, c = parts
            query = inputs + f"(assert (not (and {' '.join(claims)})))\n"
            for body in (f"({a} && {b}) && {c}", f"{a} && ({b} && {c})"):
                yield prefix + body + "\n", query, "E34"


def solve(queries):
    # Deliberately bypass Kern's Int / BitVec encoding and its parser.
    script = "(set-logic QF_BV)\n"
    script += "".join(f"(declare-const {key} (_ BitVec 64))\n" for key in NAMES)
    script += "".join(f"(push)\n{q}(check-sat)\n(pop)\n" for q in queries)
    solver = ROOT / ".venv/bin/z3"
    cmd = [solver if solver.is_file() else "z3", "-in"]
    result = subprocess.run(cmd, input=script, text=True, capture_output=True,
                            check=True, timeout=30)
    if result.stderr:
        raise AssertionError(result.stderr)
    return result.stdout.splitlines()


def parse_model(text):
    found = MODEL.findall(text)
    if MODEL.sub("", text).split() != ["(", ")"]:
        raise AssertionError(text)
    values = {key: -int(negative) if negative else int(positive)
              for key, negative, positive in found}
    if len(found) != len(values) or not all(-LIMIT <= v < LIMIT for v in values.values()):
        raise AssertionError(text)
    return values


def row_set(rows, mask):
    value = "bit(bxor(x,y),0)"
    for i in range(4):
        if rows & (1 << i):
            x = "x" if i & 1 else "bnot(x)"
            y = "y" if i & 2 else "bnot(y)"
            value = f"bor({value},bit({x},{y}))"
    return f"bit({value},{mask})"


def field_pairs():
    # All 16 Boolean functions of one bit from x and one from y.
    mask = -LIMIT | (1 << 31) | 1
    for a, b in itertools.product(range(16), repeat=2):
        left, right = row_set(a, mask), row_set(b, mask)
        for op, allowed in (("+", not (a & b)), ("-", not (~a & b))):
            yield f"law fields(x,y)={left}{op}{right}==bxor({left},{right})", allowed


def field_guards():
    # Independently allow any nonempty subset of the four input rows
    # at bit zero and at bits 31 and 63. Those sets can be disjoint.
    high = -LIMIT | (1 << 31)
    left, right = f"bit(x,{high | 1})", f"bit(y,{high | 1})"
    for low_rows, high_rows in itertools.product(range(1, 16), repeat=2):
        low = row_set(low_rows, 1)
        upper = row_set(high_rows, high)
        head = f"law guarded(x,y) req {low}==1 && {upper}=={high} = "
        for op, forbidden in (("+", 3), ("-", 2)):
            allowed = not ((low_rows | high_rows) & (1 << forbidden))
            yield head + f"{left}{op}{right}==bxor({left},{right})", allowed


def guarded_arithmetic():
    # Sign-extend before the operation. A wrapped 64-bit answer alone
    # would miss overflow. Check one changed bit in each false claim.
    for i in range(64):
        mask = literal(1 << i if i < 63 else -LIMIT)
        for op, fn, right in (("+", "bvadd", literal(0)), ("-", "bvsub", Term("y", "y"))):
            premise = f"bit(x,y)=={right.code} && z=={mask.code}"
            kind, rel, error = ("law", "==", "E34") if i % 2 else ("never", "!=", "E35")
            total = f"({fn} ((_ sign_extend 1) x) ((_ sign_extend 1) y))"
            for rhs, bv in (("bxor(x,y)", "(bvxor x y)"), ("x", "x")):
                src = f"{kind} field(x,y,z) req {premise} = bit(x{op}y,z){rel}bit({rhs},z)"
                query = (f"(assert (= (bvand x y) {right.bv}))\n(assert (= z {mask.bv}))\n"
                         f"(assert (or (distinct {total} ((_ sign_extend 1) ((_ extract 63 0) {total}))) "
                         f"(distinct (bvand ((_ extract 63 0) {total}) z) (bvand {bv} z))))\n")
                yield src, query, error


def selected_arithmetic():
    # The unselected arm may overflow. Select at width 65 before
    # checking signed range or masking, independently of Metal's XOR rule.
    for i in range(64):
        mask = literal(1 << i if i < 63 else -LIMIT)
        kind, rel, error = ("law", "==", "E34") if i % 2 else ("never", "!=", "E35")
        x, y = Term("x", "x"), Term("y", "y")
        for op, fn, rhs, bits in (("+", "bvadd", literal(0), term("bor", x, y)),
                                  ("-", "bvsub", y, term("bxor", x, y))):
            guard = f"(= (bvand x y) {rhs.bv})"
            left = "((_ sign_extend 1) x)"
            total = f"({fn} {left} ((_ sign_extend 1) y))"
            value = f"(ite {guard} {total} {left})"
            for flip in (False, True):
                def choose(arm):
                    if flip:
                        return f"(if bit(x,y)!={rhs.code} {{ x }} else {{ {arm} }})"
                    return f"(if bit(x,y)=={rhs.code} {{ {arm} }} else {{ x }})"
                expr = choose(f"x{op}y")
                for valid in (True, False):
                    goal = choose(bits.code) if valid else "x"
                    expected = f"(ite {guard} {bits.bv} x)" if valid else "x"
                    src = f"{kind} arm(x,y,z) req z=={mask.code} = bit({expr},z){rel}bit({goal},z)"
                    low = f"((_ extract 63 0) {value})"
                    query = (f"(assert (= z {mask.bv}))\n"
                             f"(assert (or (distinct {value} ((_ sign_extend 1) {low})) "
                             f"(distinct (bvand {low} z) (bvand {expected} z))))\n")
                    yield src, query, error


def skipped_overflow():
    # Pin an overflowing pair, alternating signs and arm order. The BV
    # oracle selects at width 65 and checks range before truncation.
    for i in range(64):
        mask = literal(1 << i if i < 63 else -LIMIT)
        kind, rel, error = ("law", "==", "E34") if i % 8 < 4 else ("never", "!=", "E35")
        for op, fn, rhs, pair in (
            ("+", "bvadd", literal(0), (LIMIT-1, 1) if i % 2 else (-LIMIT, -LIMIT)),
            ("-", "bvsub", Term("y", "y"), (-LIMIT, 1) if i % 2 else (0, -LIMIT)),
        ):
            a, b = map(literal, pair)
            req = f"x=={a.code} && y=={b.code} && z=={mask.code}"
            prefix = f"(assert (= x {a.bv}))\n(assert (= y {b.bv}))\n(assert (= z {mask.bv}))\n"
            left = "((_ sign_extend 1) x)"
            total = f"({fn} {left} ((_ sign_extend 1) y))"
            value = f"(ite (= (bvand x y) {rhs.bv}) {total} {left})"
            low = f"((_ extract 63 0) {value})"
            if i % 4 < 2:
                arm = f"(if bit(x,y)=={rhs.code} {{ x{op}y }} else {{ x }})"
            else:
                arm = f"(if bit(x,y)!={rhs.code} {{ x }} else {{ x{op}y }})"
            for goal, target in (("x", "x"), ("bxor(x,z)", "(bvxor x z)")):
                src = f"{kind} skip(x,y,z) req {req} = bit({arm},z){rel}bit({goal},z)"
                query = (prefix + f"(assert (or (distinct {value} ((_ sign_extend 1) {low})) "
                         f"(distinct (bvand {low} z) (bvand {target} z))))\n")
                yield src, query, error


def masked_byte(start):
    def single(k):
        value = 1 << ((start+k) % 64)
        return -LIMIT if value == LIMIT else value

    def same(mask):
        return f"bit(a,{mask})==bit(b,{mask})"

    mask = sum(single(k) for k in range(8))
    head = f"law bits(a,b,c,d,e,f,g,h) req {same(mask)} && c<d && d<e && f<g && g<h = "
    terms = [same(single(k)) for k in range(8)]
    good = head + " && ".join(terms)
    outside = single(8)
    terms[start % 8] = same(outside)
    return good, head + " && ".join(terms), mask, outside


class WordModels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        cls.src = cls.work / "source.kn"
        cls.cross = cls.work / "kern-cross"
        shutil.copy2(ROOT / "kern-cross", cls.cross)
        # A local success must never depend on a silent solver fallback.
        solver = cls.work / ".venv/bin/z3"
        solver.parent.mkdir(parents=True)
        solver.write_text("#!/bin/sh\ncat > forwarded.smt2\nexit 1\n")
        solver.chmod(0o755)
        cls.forwarded = cls.work / "forwarded.smt2"

    def check(self, source, *args, status=0):
        self.src.write_text(source)
        self.forwarded.unlink(missing_ok=True)
        result = invoke(self.work, self.cross, "--json", "check", self.src, *args, status=status)
        self.assertFalse(self.forwarded.exists(), source)
        return json.loads(result.stderr)

    def test_field_pairs(self):
        for cpu in PORTS:
            flags = ("--target", cpu)
            counts = Counter()
            for source, allowed in field_pairs():
                if allowed:
                    self.check(source, *flags)
                else:
                    self.fallback(source, *flags)
                counts[allowed] += 1
            self.assertEqual(counts, {True: 162, False: 350})

    def test_field_guards(self):
        for cpu in PORTS:
            flags = ("--target", cpu)
            counts = Counter()
            for source, allowed in field_guards():
                if allowed:
                    self.check(source, *flags, *LOCAL)
                else:
                    self.fallback(source, *flags)
                counts[allowed] += 1
            self.assertEqual(counts, {True: 98, False: 352})

    def test_field_sign_paths(self):
        # Keeping only the sign bit leaves four input pairs. Exhaust
        # their nonempty subsets with arithmetic on either arm. Here a
        # carry or borrow is exactly a signed overflow, even for 0-MIN.
        for cpu in PORTS:
            flags = ("--target", cpu)
            counts = Counter()
            for rows in range(1, 16):
                top = row_set(rows, -LIMIT)
                for op, fn in (("+", operator.add), ("-", operator.sub)):
                    value = f"bit(x,{-LIMIT}){op}bit(y,{-LIMIT})"
                    pairs = itertools.product((0, -LIMIT), repeat=2)
                    safe = all(-LIMIT <= fn(x, y) < LIMIT for j, (y, x) in enumerate(pairs)
                               if rows & (1 << j))
                    for body in (f"if {top}=={-LIMIT} {{ {value} }} else {{ 0 }}",
                                 f"if {top}!={-LIMIT} {{ 0 }} else {{ {value} }}"):
                        # Check both the executable's fits obligation
                        # and a separate law over the whole conditional.
                        xor = f"bxor(bit(x,{-LIMIT}),bit(y,{-LIMIT}))"
                        expected = body.replace(value, xor)
                        for src in ("fn main(x,y)=" + body,
                                    f"law compare(x,y)=({body})==({expected})"):
                            if safe:
                                self.check(src, *flags, *LOCAL)
                            else:
                                self.fallback(src, *flags)
                        counts[safe] += 1
            self.assertEqual(counts, {True: 28, False: 32})

    def test_field_guard_oracle(self):
        self.assertEqual(self.compare(list(guarded_arithmetic())), ["unsat", "sat"] * 128)

    def test_selected_arithmetic(self):
        self.assertEqual(self.compare(list(selected_arithmetic())), ["unsat", "sat"] * 256)

    def test_skipped_overflow(self):
        self.assertEqual(self.compare(list(skipped_overflow())), ["unsat", "sat"] * 128)

    def test_replay_audit(self):
        invoke(ROOT, "as", "--64", "tests/word_audit.s", "-o", self.work / "audit.o")
        invoke(self.work, "ld", "-z", "noexecstack", "-e", "audit_test", "audit.o", "-o", "audit")
        invoke(self.work, self.work / "audit")

    def test_replay_dependencies(self):
        head = f"law overflow(x,y) req x=={-LIMIT} && y==x"
        borrow = f"law borrow(x,y) req x==0 && y=={-LIMIT}"
        for cpu in PORTS:
            flags = ("--target", cpu)
            for src, x, error in (
                (head + " = (if bit(x,y)==0 { x+y } else { x })==0", -LIMIT, "E34"),
                (borrow + " = (if bit(x,y)==y { x-y } else { x })!=0", 0, "E34"),
                (head + " = if bit(x,y)==0 { x+y==0 } else { x==0 }", -LIMIT, "E34"),
                (head + " && (if bit(x,y)==0 { x+y } else { x })==x = bit(x,y)==0", -LIMIT, "E34"),
                (head.replace("law", "never") + " = bit(x,y)!=0 || x+y==0", -LIMIT, "E35"),
            ):
                event = self.check(src, *flags, status=1)
                self.assertEqual(event["code"], error)
                self.assertEqual(parse_model(event["model"]), {"x": x, "y": -LIMIT})
                self.assertEqual(self.check(src, *flags, *LOCAL, status=1)["code"], "E47")
            for src in (
                head + " = (if bit(x,y)!=0 { x+y } else { x })==1",
                borrow + " = (if bit(x,y)!=y { x-y } else { x })==1",
                head + " = (if bit(x,y)==0 { x+y } else { x })==x+y",
            ):
                self.fallback(src, *flags)

    def test_selected_dependencies(self):
        shared = "fn share(v,c)=bor(v,if c==0 { v } else { 0 })\n"
        reserved = (EX / "reserve-bits.kn").read_text()
        for cpu in PORTS:
            flags = ("--target", cpu)
            for src in (
                reserved,
                "fn main(x,y)=if bit(x,y)==0 { x+y } else { bor(x,y) }\n"
                "law merge(x,y)=main(x,y)==bor(x,y)",
                "fn main(x,y)=if bit(x,y)==0 { x+y } else { "
                "if bit(x,y)==y { x-y } else { bxor(x,y) } }\n"
                "law nested(x,y)=main(x,y)==bxor(x,y)",
                "law arm(x,y)=if bit(x,y)==0 { x+y==bor(x,y) } else { true }",
                "law either(x,y)=bit(x,y)!=0 || x+y==bor(x,y)",
                shared + "law ok(x,y) req bit(x,y)==0 = share(x+y,bit(x,y))==bxor(x,y)",
            ):
                self.check(src, *flags)
                self.check(src, *flags, *LOCAL)
            # No mask from a previous assertion, arm or query may leak.
            for src in (
                reserved + "law later(x,y)=bit(x,y)==0 || x+y==bor(x,y)",
                shared + "law bad(x,y)=share(x+y,bit(x,y))==bxor(x,y)",
                "law arms(x,y)=(if bit(x,y)==0 { x+y } else { x+y })==bxor(x,y)",
                "law arm(x,y)=if bit(x,y)==0 { x+y==bor(x,y) } else { x+y==bxor(x,y) }",
                "law needs(x,y)=(if bit(x,y)==0 { x+y } else { x })>=x+y",
                "law dead(x,y)=(if bit(x,y)==0 { 0 } else { bnot(bnot(x+y)) })=="
                "(if bit(x,y)==0 { 0 } else { bxor(x,y) })",
            ):
                self.fallback(src, *flags)
            # A min or max adds an ordering constraint of its own.
            # Even when its result is discarded, both inputs are read
            # by the path search. Test that edge independently.
            for bound in ("min(x+y,0)", "max(0,x+y)"):
                self.fallback("law bound(x,y)=bit((if bit(x,y)!=0 { 0 } else { "
                              + bound + " }),0)==0", *flags)
            # The final mask erases the value, but the computation
            # is still a dependency. Neither operand may be dropped.
            for live in ("bor(1,x+y)", "bor(x+y,1)", "min(x+y,0)", "max(0,x+y)",
                         "(if x+y==0 { 0 } else { 0 })"):
                self.fallback("law live(x,y)=(if bit(x,1)==0 { 0 } else { 0 })=="
                              f"bit({live},0)", *flags)

    def test_field_paths(self):
        for cpu in PORTS:
            flags = ("--target", cpu)
            for src in (
                (EX / "guarded-fields.kn").read_text(),
                "law masked(x) req bit(x,1)==0 = bit(x,1)+1==1",
                "law masked(x) req bit(x,1)==1 = bit(x,1)-1==0",
                "law signed(x,y) req bit(x,y)==0 && x>=0 && y>=0 = x+y>=0",
                "fn main(x,y)=if bit(x,y)==0 { x+y } else { bor(x,y) }",
                "fn main(x,y)=if bit(x,y)!=y { x } else { x-y }",
                "fn main(x,y)=if bit(x,y)==0 && x>=0 { x+y } else { 0 }",
            ):
                self.check(src, *flags, *LOCAL)
                self.check(src, *flags)
                self.fallback(src + "\nlaw later(a)=a+1>a", *flags)

    def test_field_models(self):
        source = (EX / "replace-bits.kn").read_text()
        for cpu in PORTS:
            flags = ("--target", cpu)
            self.check(source, *flags, *LOCAL)
            self.check(source, *flags)
            self.check("law signed(x,y,m) req x>=0 && y>=0 = bit(x,m)+bit(y,bnot(m))>=0",
                       *flags)
            self.check("law masked(x,y)=bit(x,255)+bit(y,-256)==bor(bit(x,255),bit(y,-256))",
                       *flags)
            self.check("law complement(x)=-1-bit(x,-1)==bnot(x)", *flags)
            for k in range(64):
                mask = (1 << k) if k < 63 else -LIMIT
                # Every bit, including the sign bit, must be observable.
                for kind, op, code in (("law", "==", "E34"), ("never", "!=", "E35")):
                    bad = f"{kind} wrong(x,y,m)=bit(main(x,y,m),{mask}){op}bit(x,{mask})"
                    event = self.check(source + "\n" + bad, *flags, status=1)
                    self.assertEqual(event["code"], code)
                    values = parse_model(event["model"])
                    x, y, m = (values[key] for key in "xym")
                    self.assertNotEqual(((x & ~m) | (y & m)) & mask, x & mask)

    def test_field_fallback(self):
        # The first row has x = -1. Reject even if the carry or borrow
        # appears only on a later row of a negated fits obligation.
        for cpu in PORTS:
            flags = ("--target", cpu)
            for src in (
                f"fn flag(x) req x<=0 = bit(bnot(x),{-LIMIT})+ {-LIMIT}",
                f"fn flag(x) req x<=0 = bit(x,{-LIMIT})- {-LIMIT}",
                f"fn main(x)=bit(x,1)+{LIMIT-1}",
                "law scale(x)=bit(x,1)*2<=2",
                "law unbounded(x:int)=x-bit(x,1)==bit(x,-2)",
                "law masked(x) req bit(x,2)==0 = bit(x,1)+1==1",
                "law masked(x) req bit(x,2)==2 = bit(x,1)-1==0",
                "fn main(x,y)=if bit(x,y)!=0 { x+y } else { 0 }",
                "fn main(x,y)=if bit(x,y)==0 { x-y } else { 0 }",
                "fn main(x,y)=if bit(x,y)==0 || x==y { x+y } else { 0 }",
                "fn main(x,y)=if bit(x,y)==0 { x+y } else { x+y }",
                "fn main(x,y)=if bit(x,y)==0 { x+y+1 } else { 0 }",
                "law late(x,y) req bit(x,1)==0 && x+y==0 && bit(x,y)==0 = x==0",
                "law outside(x,y:int) req bit(x,y)==0 = x+y==bor(x,y)",
                "law mixed(x)=x-bit(x,3)==bit(x,-4) law later(x)=x+1>x",
                "law hidden(x)=(if x<0 { bit(x,1)+1 } else { 0 })>=0",
            ):
                self.fallback(src, *flags)

    def test_bitvector_oracle(self):
        self.compare(list(generated()))

    def test_guarded_oracle(self):
        results = self.compare(list(guarded()))
        self.assertEqual(results, ["sat", "unsat"] * 64)

    def test_paired_oracle(self):
        results = self.compare(list(paired()))
        self.assertEqual(results, ["unsat", "sat", "sat", "sat"] * 64)

    def test_nested_oracle(self):
        results = self.compare(list(nested()))
        self.assertEqual(results, ["unsat", "sat"] * 128)
        for cpu in PORTS:
            self.check("law test(x,y) req bit(x,3)!=0 && bit(bxor(x,y),5)!=5 = bit(x,3)!=0",
                       "--target", cpu, *LOCAL)

    def test_guarded_equalities(self):
        results = self.compare(list(guarded_equalities()))
        self.assertEqual(results, ["unsat", "sat", "unsat", "sat", "sat", "unsat", "sat", "sat"]*64)
        for cpu in PORTS:
            # Only row 255 can pass all the chained equalities and both
            # guards. Use both the low and high bit in the same process.
            inputs = "a,b,c,d,e,f,g,h"
            chain = "a==b && b==c && c==d && d==e && e==f && f==g"
            req = f"{chain} && bit(a,1)!=0 && bit(h,1)!=0"
            good = f"law checklow({inputs}) req {req} = bit(bxor(a,h),1)==0\n"
            self.check(good, "--target", cpu, *LOCAL)
            fail = f"law checkhigh({inputs}) req {req} = bit(a,{-LIMIT})==0\n"
            event = self.check(good+fail, "--target", cpu, status=1)
            self.assertEqual((event["code"], event["line"]), ("E34", 2))
            model = parse_model(event["model"])
            self.assertEqual(set(model), set(inputs.split(",")))
            self.assertTrue(all(model[k] == model["a"] for k in "bcdefg"))
            self.assertEqual(model["a"] & model["h"] & 1, 1)
            self.assertLess(model["a"], 0)

    def test_many_guards(self):
        results = self.compare(list(many_guards()))
        expected = (["unsat", "unsat", "sat", "sat"]*3 + ["unsat", "sat"])*64
        self.assertEqual(results, expected)

    def test_vote_faults(self):
        laws = EX / "vote-faults.laws.kn"
        weak = self.work / "weak-vote.kn"
        weak.write_text(laws.read_text().replace(" && bit(q,r)==0", ""))
        for cpu, prefix in PORTS.items():
            images = []
            for path in (EX / "vote-bits.kn", EX / f"ports/vote-bits-{cpu}.kn"):
                source = path.read_text()
                flags = ("--target", cpu, "--laws")
                self.check(source, *flags, laws)
                output = self.work / "vote"
                invoke(self.work, self.cross, "build", self.src, *flags, laws, *LOCAL, "--strict",
                       "-o", output)
                images.append(output.read_bytes())
                event = self.check(source, *flags, weak, status=1)
                self.assertEqual((event["code"], event["path"], event["line"]), ("E34", str(weak), 2))
                vals = parse_model(event["model"])
                self.assertEqual(set(vals), set("xpqr"))
                x, p, q, r = (vals[k] for k in "xpqr")
                self.assertTrue(p and q and r and q & r)
                self.assertEqual((p & q, p & r), (0, 0))
                args = [str(x ^ v) for v in (p, q, r)]
                actual = int(invoke(self.work, *prefix, output, *args).stdout)
                self.assertEqual(actual, x ^ (q & r))
                self.assertNotEqual(actual, x)
            self.assertEqual(images[0], images[1])

    def test_cover_limits(self):
        three = "law three(x,y,z) req bit(x,1)!=0 && bit(y,2)!=0 && z!=0 = bxor(x,y)!=0"
        # Six independent positions force six links. The high half of
        # the reachable set must survive until the last position.
        masks = [1, 2, 4, 8, 16, -LIMIT]
        parts = [f"bit(a,{m})!=0" for m in masks]
        six = " && ".join(parts)
        chain = "a==b && b==c && c==d && d==e && e==f && f==g && g==h"
        law = f"law six{{}}(a,b,c,d,e,f,g,h) req {chain} && {six} = bit(h,1)!=0\n"
        for cpu in PORTS:
            flags = ("--target", cpu)
            event = self.check(three, *flags, status=1)
            self.assertEqual(event["code"], "E34")
            model = parse_model(event["model"])
            self.assertEqual(model["x"], model["y"])
            self.assertNotEqual(model["z"], 0)
            self.assertEqual(model["x"] & 3, 3)
            self.check(law.format(0), *flags, *LOCAL)
            bad = law.format(1).replace("bit(h,1)", "bit(h,32)")
            event = self.check(bad, *flags, status=1)
            self.assertEqual(event["code"], "E34")
            model = parse_model(event["model"])
            self.assertEqual(set(model), set("abcdefgh"))
            self.assertEqual(len(set(model.values())), 1)
            self.assertEqual(model["a"] & (-LIMIT | 63), -LIMIT | 31)
            # Seven differences, over budget, and inconsistent guards
            # must all preserve the complete original solver transcript.
            self.fallback(f"law seven(a) req {six} && a!=0 = bit(a,1)!=0", *flags)
            self.fallback(f"law seven(a) req {six} = bit(a,1)==0", *flags)
            self.fallback("".join(law.format(i) for i in range(2)), *flags)
            self.fallback("law empty(x,y) req bit(x,1)!=0 && bit(y,1)!=0 && "
                          "bit(bxor(x,y),1)!=0 = x==y", *flags)

    def test_excluded_projections(self):
        # Every subset of three to six forbidden values of a three-bit
        # projection. The sign bit is part of the mask. One extra bit
        # constraint fixes it to zero, so some requirements are empty.
        low = [0, 1, 1 << 31, (1 << 31) | 1]
        values = low + [x - LIMIT for x in low]
        mask = values[-1]
        expr = f"bit(x,{mask})"
        outcomes = Counter()
        for n in range(3, 7):
            for excluded in itertools.combinations(values, n):
                req = " && ".join(f"{expr}!={v}" for v in excluded)
                allowed = set(low).difference(excluded)
                prefix = f"law select(x) req bit(x,{-LIMIT})==0 && ({req}) = {expr}"
                for op in (["!="] if n == 6 else ["!=", "=="]):
                    bad = allowed & {0} if op == "!=" else allowed - {0}
                    outcomes["empty" if not allowed else "false" if bad else "valid"] += 1
                    for cpu in PORTS:
                        source = prefix + op + "0"
                        if not allowed:
                            self.fallback(source, "--target", cpu)
                        elif bad:
                            event = self.check(source, "--target", cpu, status=1)
                            self.assertEqual(event["code"], "E34")
                            model = parse_model(event["model"])
                            self.assertEqual(set(model), {"x"})
                            self.assertIn(model["x"] & mask, bad)
                        else:
                            self.assertTrue(self.check(source, "--target", cpu)["success"])
        self.assertEqual(outcomes, {"valid": 112, "false": 264, "empty": 16})

    def test_guarded_truth_table(self):
        # No solver or compiler encoding in the oracle. Every other
        # bit is masked out, so these eight projections are exhaustive.
        values = [sum(bits) for bits in itertools.product((0, 1), (0, 1 << 31), (0, -LIMIT))]
        mask = 1 | (1 << 31) | -LIMIT
        outcomes = Counter()
        for a, b, c in itertools.product(values[1:], repeat=3):
            source = f"law test(x) req bit(x,{a})!=0 && bit(x,{b})!={b} = bit(x,{c})==0"
            allowed = [x for x in values if x & a and x & b != b]
            bad = [x for x in allowed if x & c]
            outcomes["empty" if not allowed else "false" if bad else "valid"] += 1
            for cpu in PORTS:
                if not allowed:
                    # Inconsistent requirements must never certify a law.
                    self.fallback(source, "--target", cpu)
                elif bad:
                    event = self.check(source, "--target", cpu, status=1)
                    self.assertEqual(event["code"], "E34")
                    model = parse_model(event["model"])
                    self.assertEqual(set(model), {"x"})
                    self.assertIn(model["x"] & mask, bad, source)
                else:
                    self.assertTrue(self.check(source, "--target", cpu)["success"])
        self.assertEqual(outcomes, {"empty": 21, "false": 298, "valid": 24})

    def test_guarded_counterexample_and_fallback(self):
        weak = "law weak(x) req bxor(x,0)!=0 = x==-1"
        event = self.check(weak, status=1)
        self.assertEqual(event["code"], "E34")
        model = parse_model(event["model"])
        self.assertEqual(set(model), {"x"})
        self.assertNotIn(model["x"], (0, -1))
        # The same script must still reach the solver intact when
        # assumptions are requested, bypassing the local checker.
        script = invoke(self.work, self.cross, "smt", self.src).stdout
        failed = invoke(self.work, self.cross, "--json", "assumptions", self.src, status=1)
        self.assertEqual(json.loads(failed.stderr)["code"], "E40")
        self.assertEqual(self.forwarded.read_bytes(), script)

    def test_guarded_budget(self):
        # Even a valid claim must use the original transcript when
        # the shared work budget cannot cover another 256-row table.
        law = ("law proof{}(a,b,c,d,e,f,g,h) req a==b && b==c && c==d && d==e && e==f && "
               "f==g && bit(a,1)!=0 && bit(h,1)!=0 = bit(bxor(a,h),1)==0\n")
        for cpu in PORTS:
            self.check("".join(law.format(i) for i in range(20)), "--target", cpu)
            script = self.fallback("".join(law.format(i) for i in range(32)), "--target", cpu)
            self.assertLess(len(script), 65536)

    def test_paired_sources(self):
        source = ("fn main(x,m)=bxor(x,m)\n"
                  "law first(x,m,n) req m!=0 && n!=0 = main(x,m)!=x\n"
                  "law second(x,m,n) req m!=0 && n!=0 = main(x,n)!=x\n")
        for cpu in PORTS:
            for mode in ((), LOCAL):
                self.check(source, "--target", cpu, *mode)
            # All 256 rows are live. Only the all-ones row can satisfy
            # both differences at bit zero under the chained equalities.
            self.check("law same(a,b,c,d,e,f,g,h) req a==b && b==c && c==d && "
                       "d==e && e==f && f==g && bit(a,1)!=0 && bit(h,1)!=0 "
                       "= bxor(a,bnot(h))!=0", "--target", cpu, *LOCAL)
            # Formerly sent to Z3. Check the returned assignment directly.
            bad = "law several(x,y) req bit(x,1)!=0 && bit(y,2)!=0 = bxor(x,y)!=0"
            event = self.check(bad, "--target", cpu, status=1)
            self.assertEqual(event["code"], "E34")
            values = parse_model(event["model"])
            self.assertEqual(values["x"], values["y"])
            self.assertEqual(values["x"] & 3, 3)

    def compare(self, cases):
        results = solve([q for _, q, _ in cases])
        self.assertEqual(len(results), len(cases))
        self.assertEqual(set(results), {"sat", "unsat"})
        models = []
        for (source, query, error), verdict in zip(cases, results, strict=True):
            for cpu in PORTS:
                event = self.check(source, "--target", cpu, status=int(verdict == "sat"))
                if verdict == "unsat":
                    self.assertTrue(event["success"])
                    continue
                self.assertEqual(event["code"], error)
                values = parse_model(event["model"])
                self.assertEqual(set(values), set(NAMES))
                models.append(query + "".join(f"(assert (= {k} {literal(v).bv}))\n"
                                              for k, v in values.items()))
        self.assertEqual(solve(models), ["sat"] * len(models))
        print("QF_BV", dict(Counter(results)), "replayed models", len(models))
        return results

    def test_default_sources(self):
        for cpu in PORTS:
            for name in ("vote-bits", "mask"):
                for path in (EX / f"{name}.kn", EX / f"ports/{name}-{cpu}.kn"):
                    flags = ("--target", cpu, "--spec", EX / f"specs/{name}.kn")
                    for mode in ((), LOCAL):
                        self.check(path.read_text(), *flags, *mode)
            self.check((EX / "vote-bits.kn").read_text(), "--strict", "--laws",
                       EX / "vote-bits.laws.kn", "--target", cpu)
        self.check((EX / "toggle.kn").read_text())
        self.check("law bits(x) req bit(x,15)==5 && bit(x,240)==160 = bit(x,255)==165")
        self.check("law high(x)=bxor(x,-9223372036854775808)!=x")
        self.check("never same(x)=bxor(x,1)==x")
        self.check("law low(x) req bit(x,1)==1 = bxor(x,0)!=0")

    def test_guarded_sources(self):
        for cpu in PORTS:
            for mode in ((), LOCAL):
                self.check((EX / "distinct.kn").read_text(), "--target", cpu, *mode)
        # The first implication has no counterexample. The second one
        # must still produce a witness satisfying its own premise.
        source = ("law retain(x,y) req bit(x,7)!=bit(y,7) = bit(x,7)!=bit(y,7)\n"
                  "never lost(x,y) req bit(x,1)!=bit(y,1) = bit(x,2)==bit(y,2)\n")
        event = self.check(source, status=1)
        self.assertEqual((event["code"], event["line"]), ("E35", 2))
        values = parse_model(event["model"])
        self.assertEqual((values["x"] ^ values["y"]) & 3, 1)

    def test_checked_masks(self):
        portable, claims = (EX / "distinct.kn").read_text().split("\n", 1)
        laws = self.work / "distinct.laws.kn"
        laws.write_text(claims)
        output = self.work / "mask-port"
        for cpu, prefix in PORTS.items():
            mnemonic, literal = OPS[cpu][2]
            flags = ("--target", cpu, "--laws", laws, "-o", output)
            images = []
            self.forwarded.unlink(missing_ok=True)
            for source in (portable, f'fn main(x,m)=asm.checked(x,m) "{mnemonic}"',
                           f'fn main(x,m)=bytes.checked(x,m) "{literal}"'):
                self.src.write_text(source)
                invoke(self.work, self.cross, "build", self.src, *flags)
                images.append(output.read_bytes())
            self.assertEqual(len(set(images)), 1)
            run = invoke(self.work, *prefix, output, "42", str(-LIMIT))
            self.assertEqual(int(run.stdout), 42 ^ -LIMIT)
            self.assertFalse(self.forwarded.exists())
            # Another valid instruction, OR, leaves some words unchanged.
            changed = f'fn main(x,m)=bytes.checked(x,m) "{OPS[cpu][1][1]}"'
            event = self.check(changed, "--target", cpu, "--laws", laws, status=1)
            self.assertEqual((event["code"], event["line"]), ("E35", 1))
            model = parse_model(event["model"])
            self.assertNotEqual(model["m"], 0)
            self.assertEqual(model["x"] | model["m"], model["x"])

    def test_signed_calls(self):
        results = self.compare(list(signed_calls()))
        self.assertEqual(results, (["unsat"] * 2 + ["sat"] * 6) * 64)

    def test_boolean_cases(self):
        results = self.compare(list(boolean_cases()))
        self.assertEqual(Counter(results), {"sat": 576, "unsat": 192})

    def test_whole_formulas(self):
        for cpu in PORTS:
            flags = ("--target", cpu)
            for source in (
                "law branch(x) req bit(x,1)>0 || x<0 = x!=0",
                "law right(x) req bit(x,0)!=0 || x==7 = x==7",
                "law nested(x) req !(!(bit(x,1)!=0)) = x<0 || x>0",
                "law negative(x) req !(bit(x,1)==0 && bit(x,2)==0) = bit(x,3)!=0",
                "law split(x) = bit(x,1)==0 || bit(x,1)==1",
                "law flags(x,y) req bit(x,3)==0 || bit(bxor(x,y),5)!=5 = "
                "bit(x,3)==0 || bit(bxor(x,y),5)!=5",
                "law inner(x) = if (if bit(x,1)==0 { x<=0 || x>0 } else { false }) "
                "{ bit(x,1)==0 } else { x!=0 }",
                "never inverted(x) = if bit(x,1)==0 { x==1 } else { x==0 }",
            ):
                self.check(source, *flags)
                self.check(source, *flags, *LOCAL)
            for source, violates in (
                ("law boolean(x) = (if bit(x,1)==0 { true } else { false })",
                 lambda x: x & 1),
                ("law either(x) = (if bit(x,1)==0 || x<0 { 0 } else { 1 })==0",
                 lambda x: x >= 0 and x & 1),
                ("law disjunction(x)=bxor(x,0)==0 || x==-1", lambda x: x not in (0, -1)),
                ("law equality(x)=(bxor(x,0)==0)==(x==-1)", lambda x: x in (0, -1)),
                ("law last(x) req bit(x,1)==0 || x==1 = bit(x,1)==0", lambda x: x == 1),
            ):
                event = self.check(source, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                self.assertTrue(violates(parse_model(event["model"])["x"]), source)
            event = self.check("law logic(x,y) = min(bit(x,-1),y)==x || max(x,y)==y",
                               *flags, status=1)
            self.assertEqual(event["code"], "E34")
            values = parse_model(event["model"])
            self.assertGreater(values["x"], values["y"])
            for source in (
                "law empty(x) req bit(x,0)!=0 || x!=x = x==0",
                "law unbounded(x:int) req bit(x,1)==0 || x<0 = x!=1",
                "law later(x) = bit(x,1)==0 || bit(x,1)==1\n"
                "law ordinary(x) = bxor(x,1)!=x && bxor(x,0)==x",
                "law large(x) = bit(x,1)==0 || " + " || ".join(f"x=={i}" for i in range(6)),
            ):
                self.fallback(source, *flags)

    def test_disjunction_call(self):
        src = ("fn payload(x) req x>0 = bit(x,255)\n"
               "law safe(x) = bit(x,1)==0 || x<0 || payload(x)>=0")
        for cpu in PORTS:
            flags = ("--target", cpu)
            self.check(src, *flags)
            self.check(src, *flags, *LOCAL)
            event = self.check(src.replace("x<0", "x>0"), *flags, status=1)
            self.assertEqual((event["code"], event["line"]), ("E32", 2))
            x = parse_model(event["model"])["x"]
            self.assertTrue(x < 0 and x & 1)

    def test_nested_formulas(self):
        self.nested_formulas(1337418, {"valid": 243, "E34": 735, "E35": 763, "empty": 59})

    def test_nested_work_limit(self):
        self.nested_formulas(8635514, {"valid": 243, "E34": 726, "E35": 784, "empty": 47})

    def nested_formulas(self, seed, expected):
        # Truth tables over all eight assignments to three independent
        # bits. Bit k of each table is its result on assignment k.
        rng = random.Random(seed)
        masks = (1, 1 << 31, -LIMIT)
        atoms = [(f"(bit(x,{mask})!=0)", table)
                 for mask, table in zip(masks, (0xaa, 0xcc, 0xf0), strict=True)]

        def formula(depth):
            if depth == 0:
                return rng.choice(atoms)
            a, left = formula(depth-1)
            if rng.random() < 0.25:
                return f"(!{a})", 255 ^ left
            b, right = formula(rng.randrange(depth))
            op = rng.choice(("==", "!=", "||", "&&", "if", "if"))
            if op == "if":
                c, other = formula(rng.randrange(depth))
                value = (left & right) | ((255 ^ left) & other)
                return f"(if {a} {{ {b} }} else {{ {c} }})", value
            values = {"==": 255 ^ left ^ right, "!=": left ^ right,
                      "||": left | right, "&&": left & right}
            return f"({a}{op}{b})", values[op]

        counts = {cpu: Counter() for cpu in PORTS}
        for _ in range(1800):
            guard, allowed = formula(rng.randrange(3))
            goal, table = formula(rng.randrange(1, 5))
            kind = rng.choice(("law", "never"))
            src = f"{kind} foo(x) req {guard} = {goal}"
            bad = allowed & (table if kind == "never" else 255 ^ table)
            self.src.write_text(src)
            for cpu in PORTS:
                flags = ("--target", cpu)
                self.forwarded.unlink(missing_ok=True)
                result = subprocess.run([self.cross, "--json", "check", self.src, *flags],
                                        cwd=self.work, capture_output=True, timeout=10)
                event = json.loads(result.stderr)
                if self.forwarded.exists():
                    self.assertEqual((result.returncode, event["code"]), (1, "E40"))
                    script = invoke(self.work, self.cross, "smt", self.src, *flags).stdout
                    self.assertEqual(self.forwarded.read_bytes(), script)
                    self.assertFalse(allowed, src)
                    counts[cpu]["empty"] += 1
                    continue
                self.assertTrue(allowed, src)
                self.assertEqual(result.returncode, int(bool(bad)), src)
                if not bad:
                    self.assertTrue(event["success"], src)
                    counts[cpu]["valid"] += 1
                    continue
                self.assertEqual(event["code"], "E34" if kind == "law" else "E35", src)
                x = parse_model(event["model"])["x"]
                k = sum(1 << i for i, mask in enumerate(masks) if x & mask)
                self.assertTrue(bad & (1 << k), src)
                counts[cpu][event["code"]] += 1
        for cpu in PORTS:
            self.assertEqual(counts[cpu], expected, (seed, cpu, counts[cpu]))

    def test_possible_differences(self):
        # Equal masked bytes imply equal individual bits. Asking about
        # the next bit instead must leave a reachable counterexample.
        for cpu in PORTS:
            flags = ("--target", cpu)
            for start in range(64):
                good, bad, mask, outside = masked_byte(start)
                self.check(good, *flags, *LOCAL)
                event = self.check(bad, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                model = parse_model(event["model"])
                a, b, c, d, e, f, g, h = (model[key] for key in "abcdefgh")
                self.assertTrue(c < d < e and f < g < h)
                self.assertEqual((a ^ b) & mask, 0)
                self.assertNotEqual((a ^ b) & outside, 0)
            # Individually attainable differences can require incompatible
            # rows at the same position. Never accept on this filter alone.
            self.fallback("law empty(x) req (x==x || x!=x) && bit(x,1)!=0 && "
                          "bit(x,1)!=1 = x==0", *flags)
            # Even when every difference is impossible, scanning and
            # forming the masks must still consume the shared budget.
            good, _, _, _ = masked_byte(0)
            self.fallback(good + " && bit(a,1)==bit(b,1)" * 50, *flags)

    def test_repeated_differences(self):
        # The OR makes the whole path search consider all six requirements.
        parts = [f"bit(x,{1 << k})!=0" for k in range(6)]
        prefix = "law repeat_mask(x,y) req (x==x || y==y) && " + " && ".join(parts)
        for cpu in PORTS:
            flags = ("--target", cpu)
            for duplicate in parts:
                self.check(f"{prefix} && {duplicate} = bit(x,63)!=0", *flags, *LOCAL)
            # An unmatched seventh difference must still fall back, including
            # a changed input, mask, operator or right operand.
            for other in ("bit(y,1)!=0", "bit(x,64)!=0", "bor(x,1)!=0", "bit(x,1)!=2"):
                self.fallback(f"{prefix} && {other} = bit(x,63)!=0", *flags)
            # Equal operands in a signed comparison are not a disequality.
            # Reusing its slot could discard the requirement on bit 0.
            mixed = ("law mixed(x) req bit(x,1)>=0 && bit(x,1)!=0 = bit(x,1)==1")
            self.check(mixed, *flags, *LOCAL)
            for first, second in ((1, 1 << 31), (-LIMIT, 1), (2, -LIMIT)):
                a, b = (f"bit(x,{mask})!=0" for mask in (first, second))
                for body in (f"{a} && {b}", f"{b} && {a}"):
                    src = f"law need_flags(x) req {a} = {body}"
                    event = self.check(src, *flags, status=1)
                    self.assertEqual(event["code"], "E34")
                    x = parse_model(event["model"])["x"]
                    self.assertNotEqual(x & first, 0)
                    self.assertEqual(x & second, 0)
                    self.check(f"law both_flags(x) req {a} && {b} = {body}", *flags, *LOCAL)

    def test_boolean_choice_limit(self):
        # A balanced formula reaches the choice limit before the parser
        # depth limit. The first path already witnesses a false never.
        def tree(n):
            if n == 1:
                return "(bit(x,1)==0 || bit(x,1)==1)"
            return f"({tree(n//2)} && {tree(n-n//2)})"

        for cpu in PORTS:
            src = "never counter(x) req {} = bit(x,1)==0"
            event = self.check(src.format(tree(64)), "--target", cpu, status=1)
            self.assertEqual(event["code"], "E35")
            self.assertEqual(parse_model(event["model"])["x"] & 1, 0)
            self.fallback(src.format(tree(65)), "--target", cpu)

    def test_boolean_premises(self):
        values = [sum(bits) for bits in itertools.product((0, 1), (0, 1 << 31), (0, -LIMIT))]
        mask = 1 | (1 << 31) | -LIMIT
        counts = Counter()
        for a, b, c in itertools.product(values, repeat=3):
            allowed = [x for x in values if x & a or x & b]
            bad = [x for x in allowed if not x & c]
            counts["empty" if not allowed else "false" if bad else "valid"] += 1
            # A true first predicate must not constrain the second one.
            for guard in (f"bit(x,{a})!=0 || bit(x,{b})!=0",
                          f"if bit(x,{a})==0 {{ bit(x,{b})!=0 }} else {{ true }}"):
                source = f"law checkmask(x) req ({guard}) = bit(x,{c})!=0"
                for cpu in PORTS:
                    if not allowed:
                        self.fallback(source, "--target", cpu)
                    elif bad:
                        event = self.check(source, "--target", cpu, status=1)
                        self.assertEqual(event["code"], "E34")
                        self.assertIn(parse_model(event["model"])["x"] & mask, bad, source)
                    else:
                        self.check(source, "--target", cpu)
        self.assertEqual(counts, {"empty": 8, "valid": 117, "false": 387})

    def test_exclusive_flags(self):
        src = (EX / "exclusive.kn").read_text()
        output = self.work / "exclusive"
        cases = [*range(256), -LIMIT, -LIMIT+1, -LIMIT+2, -3, -2, -1, LIMIT-1]
        for cpu, prefix in PORTS.items():
            flags = ("--target", cpu, "--spec", EX / "specs/exclusive.kn")
            self.check(src, *flags)
            invoke(self.work, self.cross, "build", self.src, *flags, *LOCAL, "-o", output)
            for x in cases:
                result = invoke(self.work, *prefix, output, str(x))
                self.assertEqual(int(result.stdout), int(x & 3 in (1, 2)))
            original = output.read_bytes()
            for op, evaluate in (("==", operator.eq), ("||", operator.or_), ("&&", operator.and_)):
                wrong = src.replace(")!=(", f"){op}(")
                event = self.check(wrong, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                values = parse_model(event["model"])
                x, out = values["x"], values["out"]
                self.assertEqual(out, int(evaluate(bool(x & 1), bool(x & 2))))
                self.assertNotEqual(out, int(x & 3 in (1, 2)))
                invoke(self.work, self.cross, "build", self.src, *flags, "-o", output, status=1)
                self.assertEqual(output.read_bytes(), original)
                self.assertFalse(self.forwarded.exists())

    def test_signed_conditionals(self):
        results = self.compare(list(signed_conditionals()))
        self.assertEqual(Counter(results), {"sat": 704, "unsat": 704})

    def test_signed_extrema(self):
        results = self.compare(list(signed_extrema()))
        self.assertEqual(Counter(results), {"sat": 512, "unsat": 512})

    def test_conditional_premises(self):
        # Signed comparison can select a different arm when bit 63 is
        # present. These are all possible inputs after masking. Check
        # both spellings to exercise either arm as a requirement witness.
        values = [sum(bits) for bits in itertools.product((0, 1), (0, 1 << 31), (0, -LIMIT))]
        mask = 1 | (1 << 31) | -LIMIT
        outcomes = Counter()
        for a, b, c in itertools.product(values, repeat=3):
            allowed = [x for x in values if (x & b if (x & a) < (x & b) else x & c)]
            bad = [x for x in allowed if (x & a) == 0]
            outcomes["empty" if not allowed else "false" if bad else "valid"] += 1
            for cpu in PORTS:
                flags = ("--target", cpu)
                for guard, yes, no in ((f"bit(x,{a})<bit(x,{b})", b, c),
                                       (f"bit(x,{b})<=bit(x,{a})", c, b)):
                    src = (f"law test(x) req (if {guard} {{ bit(x,{yes}) }} else {{ bit(x,{no}) }})"
                           f"!=0 = bit(x,{a})!=0")
                    if not allowed:
                        self.fallback(src, *flags)
                    elif bad:
                        event = self.check(src, *flags, status=1)
                        self.assertEqual(event["code"], "E34")
                        self.assertIn(parse_model(event["model"])["x"] & mask, bad, src)
                    else:
                        self.assertTrue(self.check(src, *flags)["success"])
        self.assertEqual(outcomes, {"valid": 115, "false": 362, "empty": 35})

    def test_conditional_paths(self):
        def chain(n):
            return "law chain(x,y) = " + "(if bit(x,1)==0 { "*n + "y" + " } else { y })"*n + "==y"

        call = "fn positive(x) req x>=0 = bit(x,255)\n"
        good = "law selected(x) = (if x>=0 { positive(x) } else { bit(x,255) })>=0"
        for cpu in PORTS:
            flags = ("--target", cpu)
            for src in (
                call + good,
                "law only(x) req (if bit(x,1)==0 { 0 } else { x })!=0 = bit(x,1)==1",
                "law always(x) = (if true { bxor(x,0) } else { x })==x",
                "law skip(x) = (if false { bnot(x) } else { bxor(x,0) })==x",
                "fn main(x,y) = if bit(x,1)==0 { x } else { y }\n"
                "law even(x,y) req bit(y,1)==0 = bit(main(x,y),1)==0",
                chain(5),
            ):
                self.check(src, *flags, *LOCAL)
                self.check(src, *flags)
            for yes, no, bit in (("bnot(x)", "x", 0), ("x", "bnot(x)", 1)):
                src = f"law arm(x) = (if bit(x,1)==0 {{ {yes} }} else {{ {no} }})==x"
                event = self.check(src, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                self.assertEqual(parse_model(event["model"])["x"] & 1, bit)
            # The true arm can now use the fact that x is even. The
            # second version forces the witness into that exact arm.
            for other in ("false", "true"):
                src = "law boolean(x) = (if bit(x,1)==0 { x+1>0 } else { " + other + " })"
                event = self.check(src, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                x = parse_model(event["model"])["x"]
                self.assertFalse(x+1 > 0 if x & 1 == 0 else other == "true")
            for src in (
                "law empty(x) req (if bit(x,1)==0 { bit(x,1) } else { 0 })!=0 = x==0",
                "law wide(x:int) = (if bit(x,1)==0 { x } else { 0 })==x",
                "law unproved(x) = (if bit(x,1)==0 { x } else { x+1 })==x",
                "law boolean(x) = (if bit(x,2)==0 { x+1>0 } else { false })",
                "law either(x) = (if bit(x,1)==0 || x+1<0 { 0 } else { 1 })==0",
                call + good.replace("if x>=0", "if x<0"),
                # Popping the first law must not change how the next query is handled.
                chain(1) + "\nlaw later(x) = bxor(x,1)!=x && bxor(x,0)==x",
                chain(6),
            ):
                self.fallback(src, *flags)

    def test_flagged_byte(self):
        src = (EX / "flagged-byte.kn").read_text()
        output = self.work / "flagged"
        cases = [(x, x-128) for x in range(256)]
        cases.extend(itertools.product((-LIMIT, -257, -128, -1, 256, 513, LIMIT-1),
                                       (-LIMIT, -1, 0, 1, LIMIT-1)))
        for cpu, prefix in PORTS.items():
            flags = ("--target", cpu, "--spec", EX / "specs/flagged-byte.kn")
            self.check(src, *flags)
            invoke(self.work, self.cross, "build", self.src, *flags, *LOCAL, "-o", output)
            for x, y in cases:
                answer = invoke(self.work, *prefix, output, str(x), str(y))
                self.assertEqual(int(answer.stdout), y if x & 128 else x & 127)
            original = output.read_bytes()
            for flag, payload in ((64, 127), (128, 63)):
                wrong = src.replace("128", str(flag)).replace("127", str(payload))
                event = self.check(wrong, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                values = parse_model(event["model"])
                x, y, out = (values[k] for k in ("x", "y", "out"))
                self.assertEqual(out, y if x & flag else x & payload)
                self.assertNotEqual(out, y if x & 128 else x & 127)
                invoke(self.work, self.cross, "build", self.src, *flags, "-o", output, status=1)
                self.assertEqual(output.read_bytes(), original)
                self.assertFalse(self.forwarded.exists())

    def test_extreme_paths(self):
        def steps(names, base, n):
            return f"law steps({names}) = " + "min("*n + base + ",y)"*n + "<=y"

        a = "bxor(x,0)"
        wide = "x,y,c,d,e,f,g,h"
        b = "bxor(bxor(x,c),bxor(bxor(d,e),bxor(f,bxor(g,h))))"
        for cpu in PORTS:
            flags = ("--target", cpu)
            for source in (
                "fn meet(x,y) req x>=0 && y>=0 = bit(x,y)\n"
                "law mask(x,y) req x>=0 && y>=0 = meet(x,y)<=min(x,y)",
                "law sort(x,y) = bxor(min(x,y),max(x,y))==bxor(x,y)",
                "law absorb(x,y) = max(min(bxor(x,0),y),y)==y",
                "law tie(x) = min(bxor(x,0),x)==x",
                # The only valid requirement witness is on the right branch.
                "law right(x,y) req max(bit(x,255),y)>255 = y>255",
                steps("x,y", a, 5), steps(wide, b, 3),
            ):
                self.check(source, *flags, *LOCAL)
                self.check(source, *flags)
            for source in (
                "law empty(x,y) req min(bit(x,255),y)>255 = bit(x,255)==255",
                "law unbounded(x:int,y) = min(bit(x,1),y)<=y",
                "law logic(x,y) = min(bit(x,-1),y)==x || max(x,y+1)==y",
                "law wider(x,y) = max(bit(x,1),y+1)>=0",
                # Six selections plus a comparison exceed the relation limit.
                # Four with eight inputs fit that limit but exhaust the work budget.
                steps("x,y", a, 6), steps(wide, b, 4),
            ):
                self.fallback(source, *flags)
            for op, relation in (("max", operator.lt), ("min", operator.gt)):
                # Only the second branch can violate this claim.
                src = f"law later(x,y) = {op}(bit(x,-1),y)==x"
                event = self.check(src, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                model = parse_model(event["model"])
                self.assertTrue(relation(model["x"], model["y"]))
            event = self.check("law tied(x,y) req x==y = min(bxor(x,0),y)!=y", *flags, status=1)
            self.assertEqual(event["code"], "E34")
            model = parse_model(event["model"])
            self.assertEqual(model["x"], model["y"])

    def test_word_clamp(self):
        clip = "fn clip(x,lo,hi) req lo<=hi = clamp(bit(x,255),lo,hi)\n"
        safe = "law safe(x,lo,hi) req lo<=hi = clip(x,lo,hi)>=lo && clip(x,lo,hi)<=hi"
        reversed_bounds = ("law swapped(x,y,z) req bit(y,255)<bit(z,255) = "
                           "clamp(bit(x,255),bit(z,255),bit(y,255))>=0")
        for cpu in PORTS:
            flags = ("--target", cpu)
            # The interval check has no word operation yet. Its success
            # must not prove the later law or change unrelated scripts.
            self.check(clip + safe, *flags)
            self.check(clip + safe, *flags, *LOCAL)
            for relation, strict, end in ((">=lo", ">lo", "lo"), ("<=hi", "<hi", "hi")):
                event = self.check(clip + safe.replace(relation, strict), *flags, status=1)
                self.assertEqual((event["code"], event["line"]), ("E34", 2))
                model = parse_model(event["model"])
                lo, hi = model["lo"], model["hi"]
                self.assertLessEqual(lo, hi)
                self.assertEqual(min(max(model["x"] & 255, lo), hi), model[end])
            event = self.check(reversed_bounds, *flags, status=1)
            self.assertEqual(event["code"], "E32")
            model = parse_model(event["model"])
            self.assertLess(model["y"] & 255, model["z"] & 255)
            self.fallback("fn unused(x)=bit(x,1)\n" + clip.replace("bit(x,255)", "x") + safe, *flags)
            self.fallback("fn main(x,lo,hi)=clamp(bit(x,255),lo,hi)", *flags)

    def test_peak_byte(self):
        src = (EX / "peak-byte.kn").read_text()
        spec = EX / "specs/peak-byte.kn"
        output = self.work / "peak"
        values = (-LIMIT, -257, -2, -1, 0, 1, 127, 128, 255, 256, 513, LIMIT-1)
        for cpu, prefix in PORTS.items():
            flags = ("--target", cpu, "--spec", spec)
            self.check(src, *flags)
            invoke(self.work, self.cross, "build", self.src, *flags, *LOCAL, "-o", output)
            for x, y in itertools.product(values, repeat=2):
                result = invoke(self.work, *prefix, output, str(x), str(y))
                self.assertEqual(int(result.stdout), max(x & 255, y & 255))
            image = output.read_bytes()
            for wrong in (src.replace("max", "min"), src.replace("255", "127", 1)):
                event = self.check(wrong, *flags, status=1)
                self.assertEqual(event["code"], "E34")
                values_by_name = parse_model(event["model"])
                x, y, out = (values_by_name[k] for k in ("x", "y", "out"))
                actual = min(x & 255, y & 255) if "min" in wrong else max(x & 127, y & 255)
                self.assertEqual(out, actual)
                self.assertNotEqual(out, max(x & 255, y & 255))
                invoke(self.work, self.cross, "build", self.src, *flags, "-o", output, status=1)
                self.assertEqual(output.read_bytes(), image)
                self.assertFalse(self.forwarded.exists())

    def test_signed_paths(self):
        for cpu in PORTS:
            flags = ("--target", cpu)
            self.check((EX / "word-contract.kn").read_text(), *flags)
            # A consistency witness can come from a later alternative.
            self.check("law later(x) req !(bit(x,1)>=0 && x<0) = x>=0", *flags)
            # Four combinations, two of which force opposite signs.
            self.check("law signs(x,y) req bit(x,1)>=0 && !(x>=0 && y>=0) && "
                       "!(x<=0 && y<=0) = x!=y", *flags)
            # A matching equality in a failed branch must not filter its sibling.
            source = "law separate(x) req bit(x,1)==0 = x>=-9223372036854775808 && (x!=1 && x<0)"
            model = parse_model(self.check(source, *flags, status=1)["model"])
            self.assertGreaterEqual(model["x"], 0)
            self.assertEqual(model["x"] & 1, 0)
            meet = "fn meet(a,b) req a>=0 && b>=0 = bit(a,b)\n"
            for arg, required, negative in (("bit(x,x),y", "y", "x"), ("x,bxor(y,0)", "x", "y")):
                source = meet + f"law broken(x,y) req {required}>=0 = meet({arg})<=x"
                error = self.check(source, *flags, status=1)
                self.assertEqual((error["code"], error["line"]), ("E32", 2))
                values = parse_model(error["model"])
                self.assertGreaterEqual(values[required], 0)
                self.assertLess(values[negative], 0)
            for source in (
                meet + "law broken(x,y) req x>=0 = meet(x,y)<=x",
                "fn spare(x)=bit(x,1) law ordinary(x) req x>=0 = x>=0",
                "law empty(x) req !(bit(x,1)>=0 && x>=-9223372036854775808) = x==0",
                "law unbounded(x:int) = bit(x,1)>=0 && x<=9223372036854775807",
                "law later(x) req bit(x,1)>=0 = x>=-9223372036854775808 && x+1>x",
            ):
                self.fallback(source, *flags)

    def test_signed_path_limits(self):
        good = "bit(x,1)>=0"
        deep = "law deep(x) = " + " && ".join([good] * 59)
        # Each alternative needs its own bounded search. The earlier
        # successful branches must not discharge an unchecked last one.
        chain = ("law chain(a,b,c,d,e,f,g,h) req bxor(a,g)<b && b<=c && c<d && "
                 "d<=e && e<=bxor(f,h) = ")
        goal = "bxor(a,g)<bxor(f,h)"
        for cpu in PORTS:
            flags = ("--target", cpu)
            self.check(deep, *flags)
            self.fallback(deep + " && " + good, *flags)
            for index in (0, 1, 32, 58):
                leaves = [good] * 59
                leaves[index] = "bit(x,1)<0"
                event = self.check("law deep(x) = " + " && ".join(leaves), *flags, status=1)
                self.assertEqual(event["code"], "E34")
                self.assertEqual(set(parse_model(event["model"])), {"x"})
            self.check(chain + " && ".join([goal] * 2), *flags)
            self.fallback(chain + " && ".join([goal] * 3), *flags)

    def test_signed_specs(self):
        mask = LIMIT - 1
        bounds = f"bit(out,{mask})<=bit(x,{mask}) && bit(out,{mask})<=bit(y,{mask})"
        spec = self.work / "bounds.kn"
        output = self.work / "meet"
        portable = "fn main(x,y)=bit(x,y)"
        for cpu, prefix in PORTS.items():
            flags = ("--target", cpu, "--spec", spec)
            spec.write_text(f"spec(x,y)=out==bit(x,y) && {bounds}")
            mnemonic, code = OPS[cpu][0]
            images = []
            self.forwarded.unlink(missing_ok=True)
            for source in (portable, f'fn main(x,y)=asm.checked(x,y) "{mnemonic}"',
                           f'fn main(x,y)=bytes.checked(x,y) "{code}"'):
                self.src.write_text(source)
                invoke(self.work, self.cross, "build", self.src, *flags, "-o", output)
                images.append(output.read_bytes())
            self.assertFalse(self.forwarded.exists())
            self.assertEqual(len(set(images)), 1)
            run = invoke(self.work, *prefix, output, "-7", "42")
            self.assertEqual(int(run.stdout), -7 & 42)
            wrong = f'fn main(x,y)=bytes.checked(x,y) "{OPS[cpu][1][1]}"'
            event = self.check(wrong, *flags, status=1)
            self.assertEqual(event["code"], "E34")
            model = parse_model(event["model"])
            self.assertEqual(model["out"], model["x"] | model["y"])
            self.assertNotEqual(model["out"], model["x"] & model["y"])
            # Bounds alone leave more than one possible result.
            spec.write_text(f"spec(x,y)={bounds}")
            event = self.check(portable, *flags, status=1)
            self.assertEqual(event["code"], "E69")
            model = parse_model(event["model"])
            self.assertNotEqual(model["out"], model["x"] & model["y"])
            for name in ("x", "y"):
                self.assertLessEqual(model["out"] & mask, model[name] & mask)

    def test_signed_positions(self):
        self.compare(list(signed_positions()))

    def test_signed_chains(self):
        self.compare(list(signed_chains()))

    def test_signed_mixed(self):
        self.compare(list(signed_mixed()))

    def check_sparse(self, source, pairs, bad):
        for cpu in PORTS:
            if not pairs:
                self.fallback(source, "--target", cpu)
                continue
            event = self.check(source, "--target", cpu, status=int(bool(bad)))
            if bad:
                self.assertEqual(event["code"], "E34")
                model = parse_model(event["model"])
                self.assertIn((model["x"], model["y"]), bad)
            else:
                self.assertTrue(event["success"])

    def test_signed_choices(self):
        # Two independent premise choices, then either half of the claim.
        # Enumerate all 64 pairs of sparse signed words directly in Python.
        ops = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}
        mask = -LIMIT | (1 << 31) | 1
        words = [a | b | c for a, b, c in itertools.product((-LIMIT, 0), (0, 1 << 31), (0, 1))]
        counts = Counter()
        for p, q, r, s, limit in itertools.product(ops, ops, ops, ops, (0, LIMIT - 1)):
            source = (f"law choices(x,y) req bit(x,{mask})==x && bit(y,{mask})==y && "
                      f"!(x{p}y && x{q}{limit}) && !(y{r}x && y{s}{limit}) = x>=0 && y>=0")
            pairs = [(x, y) for x in words for y in words
                     if not (ops[p](x, y) and ops[q](x, limit))
                     and not (ops[r](y, x) and ops[s](y, limit))]
            bad = [(x, y) for x, y in pairs if x < 0 or y < 0]
            counts["empty" if not pairs else "refuted" if bad else "proved"] += 1
            self.check_sparse(source, pairs, bad)
        self.assertEqual(counts, {"proved": 12, "refuted": 476, "empty": 24})
        print("signed choices", dict(counts))

    def test_signed_sparse(self):
        # All 64 pairs, including the sign bit and two wide gaps.
        ops = dict(zip(RELATIONS, (operator.lt, operator.le, operator.gt, operator.ge,
                                   operator.eq, operator.ne), strict=True))
        mask = -LIMIT | (1 << 31) | 1
        words = [a | b | c for a, b, c in itertools.product((-LIMIT, 0), (0, 1 << 31), (0, 1))]
        counts = Counter()
        for p, q, r in itertools.product(ops, repeat=3):
            source = (f"law sparse(x,y) req bit(x,{mask})==x && bit(y,{mask})==y && "
                      f"x{p}y && y{q}bxor(x,{mask}) = bit(x,1){r}bit(y,1)")
            pairs = [(x, y) for x in words for y in words if ops[p](x, y) and ops[q](y, x ^ mask)]
            bad = [(x, y) for x, y in pairs if not ops[r](x & 1, y & 1)]
            counts["empty" if not pairs else "refuted" if bad else "proved"] += 1
            self.check_sparse(source, pairs, bad)
        self.assertEqual(counts, {"refuted": 190, "proved": 20, "empty": 6})
        print("signed sparse", dict(counts))

    def test_signed_budget(self):
        chain = ("law chain{}(a,b,c,d,e,f,g,h) req bxor(a,g)<b && b<=c && c<d && "
                 "d<=e && e<=bxor(f,h) = bxor(a,g)<bxor(f,h)\n")
        for cpu in PORTS:
            flags = ("--target", cpu)
            two = chain.format(1) + chain.format(2)
            self.check(two, *flags)
            self.fallback(two + chain.format(3), *flags)
            # All eight input bits must be set at the sign position.
            source = ("law full(a,b,c,d,e,f,g,h) req a==b && b==c && c==d && d==e && "
                      "e==f && f==g && g==h && bit(a,h)<0 = a>=0")
            event = self.check(source, *flags, status=1)
            self.assertEqual(event["code"], "E34")
            values = parse_model(event["model"])
            self.assertEqual(set(values), set("abcdefgh"))
            self.assertEqual(len(set(values.values())), 1)
            self.assertLess(values["a"], 0)

    def test_signed_boundaries(self):
        for cpu in PORTS:
            flags = ("--target", cpu)
            self.check((EX / "word-order.kn").read_text(), *flags)
            for source in (
                "law mask(x,y) req x>=0 && y>=0 = bit(x,y)<=x",
                "law flip(x,y) req x<y = bnot(x)>bnot(y)",
                "never equal(x,y) req bit(x,1)!=0 && x==y = bxor(x,y)<0",
                "law same(x,y) req bit(x,y)<=x && bit(x,y)>=x = bit(x,y)==x",
                "law endpoints(x) req bxor(x,0)>=-9223372036854775808 = bnot(x)<=9223372036854775807",
            ):
                self.check(source, *flags, *LOCAL)
                self.check(source, *flags)
            for source in (
                "law impossible(x) req bit(x,1)>1 = x!=x",
                "law outside(x:int) req bit(x,1)>=0 = x<=9223372036854775807",
                "law wider(x) req bit(x,1)>0 = x+1>x",
                "law branch(x) req bit(x,1)>0 || x+1<0 = x!=0",
                "law seven(x) req bit(x,1)>=0 && x>=0 && x>=0 && x>=0 && x>=0 && x>=0 = x>=0",
            ):
                self.fallback(source, *flags)

    def test_signed_models(self):
        for value in (-LIMIT, -1, 0, 1, 165, LIMIT-1):
            src = f"law a(x) req bit(x,-1)=={value} = x!={value}"
            err = self.check(src, status=1)
            self.assertEqual(err["code"], "E34")
            self.assertEqual(parse_model(err["model"]), {"x": value})
        err = self.check("never bad(x)=bxor(x,0)==x", status=1)
        self.assertEqual(err["code"], "E35")
        self.assertEqual(parse_model(self.check("law bad()=bxor(0,1)==0", status=1)["model"]), {})

    def test_spec_failure_is_real(self):
        self.src.write_text("fn main(a,b,m)=bor(bit(a,m),bit(b,m))")
        spec = EX / "specs/mask.kn"
        output = self.work / "published"
        output.write_bytes(b"old")
        for cpu in PORTS:
            result = invoke(self.work, self.cross, "--json", "build", self.src, "--spec", spec,
                            "--target", cpu, "-o", output, status=1)
            event = json.loads(result.stderr)
            self.assertEqual((event["code"], event["path"], event["line"]), ("E34", str(spec), 1))
            self.assertEqual(output.read_bytes(), b"old")
            vals = parse_model(event["model"])
            a, b, m, out = (vals[k] for k in ("a", "b", "m", "out"))
            self.assertEqual(out, (a & m) | (b & m))
            self.assertNotEqual(out, b ^ ((a ^ b) & m))

    def test_full_fallback(self):
        for source in [
            "fn unused(x)=bxor(x,0) law ordinary(x)=x==x",
            "law ordinary(x)=x==x",
            "law outside(x:int)=bxor(x,0)==x",
            "law weak(x:int) req bxor(x,0)!=0 = x==-1",
            "law unsupported(x,y) req bit(x,3)!=0 && bit(y,1)!=0 = bit(x+y,1)==0",
            "law earlier(x) req bit(x,1)!=0 = bit(x,1)==1 law later(x)=x<5",
            "law disjunction(x)=bxor(x,0)==0 || x+1==-1",
            "law vacuous(x) req bit(x,0)==1 = bxor(x,x)==0",
            "law impossible(x) req bit(x,1)==0 && bit(x,1)!=0 = bxor(x,x)==0",
            "law outside(x,y:int) req bit(x,3)!=0 && bit(bxor(x,y),5)!=5 = bit(x,3)!=0",
            "law overflow(x,y) req bit(x,3)!=0 && bit(y+1,5)!=5 = bit(x,3)!=0",
            "law empty(x) req bit(x,1)!=0 && bit(x,1)!=1 = bxor(x,0)==x",
            "law correct(x)=bxor(x,0)==x law later(x)=x<5",
            "law many(a,b,c,d,e,f,g,h,i) req b==c && d==e && f==g && g==h = bxor(a,i)==bxor(i,a)",
            # Failure of a bit projection for this conjunction is spurious.
            "law combined(x)=bxor(x,1)!=x && bxor(x,0)==x",
        ]:
            self.fallback(source)

    def fallback(self, source, *flags):
        self.src.write_text(source)
        self.forwarded.unlink(missing_ok=True)
        script = invoke(self.work, self.cross, "smt", self.src, *flags).stdout
        failed = invoke(self.work, self.cross, "--json", "check", self.src, *flags, status=1)
        self.assertEqual(json.loads(failed.stderr)["code"], "E40", source)
        self.assertEqual(self.forwarded.read_bytes(), script)
        return script

    def test_strict_challenge(self):
        self.src.write_text("fn main(x)=bxor(x,1)")
        laws = self.work / "weak.kn"
        laws.write_text("law hollow(x)=main(x)==main(x)")
        failed = invoke(self.work, ROOT / "kern", "--json", "check", self.src,
                        "--strict", "--laws", laws, status=1)
        self.assertEqual(json.loads(failed.stderr)["code"], "E52")


if __name__ == "__main__":
    unittest.main()
