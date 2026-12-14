"""Paired compiler inputs. Deliberately defective variants are never executed."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Case:
    name: str
    args: str
    kern: tuple[str, str]  # defective, corrected
    rust: tuple[str, str]
    diagnostic: str
    rust_warning: str = ""
    rule: tuple[str, str] = ("", "")
    assertion: tuple[str, str] = ("", "")


# The unguarded operators are negative fixtures for both compilers. Keep
# arithmetic checked or saturating in the accepted implementations.
ARITHMETIC = (
    Case("Increment", "x",
         ("x + 1", "if x == 9223372036854775807 { x } else { x + 1 }"),
         ("x + 1", "x.saturating_add(1)"), "E30"),
    Case("Divide", "x",
         ("42 / x", "if x == 0 { 0 } else { 42 / x }"),
         ("42 / x", "42_i64.checked_div(x).unwrap_or_default()"), "E31"),
    Case("Negate", "x",
         ("-x", "if x == -9223372036854775808 { 9223372036854775807 } else { -x }"),
         ("-x", "x.saturating_neg()"), "E30"),
)

HYGIENE = (
    Case("Ignored parameter", "x, limit",
         ("x", "min(x,limit)"), ("x", "x.min(limit)"), "E16", "unused_variables"),
    Case("Discarded local", "x",
         ("{ let cap = min(x,100); x }", "min(x,100)"),
         ("let cap = x.min(100); x", "x.min(100)"), "E16", "unused_variables"),
    Case("Shadowed name", "x",
         ("{ let x = min(x,100); if x == 0 { 1 } else { x } }",
          "{ let cap = min(x,100); if cap == 0 { 1 } else { cap } }"),
         ("let x = x.min(100); if x == 0 { 1 } else { x }",
          "let cap = x.min(100); if cap == 0 { 1 } else { cap }"), "E15"),
)

JOBS = "a, p, b, q"
PICK = "if p > q { a } else { if q > p { b } else { min(a,b) } }"
PICK_RS = ("match p.cmp(&q) { std::cmp::Ordering::Greater => a, "
           "std::cmp::Ordering::Less => b, std::cmp::Ordering::Equal => a.min(b) }")
TIES = (
    Case("Arrival order", JOBS,
         ("if p >= q { a } else { b }", PICK),
         ("if p >= q { a } else { b }", PICK_RS), "E34",
         rule=("law stable(a,p,b,q) = main(a,p,b,q) == main(b,q,a,p)",) * 2,
         assertion=("answer == candidate(b,q,a,p)",) * 2),
    Case("Two legal winners", JOBS, (PICK, PICK), (PICK_RS, PICK_RS), "E69",
         rule=("spec(a,p,b,q) = (p >= q && out == a) || (q >= p && out == b)",
               "spec(a,p,b,q) = (p > q && out == a) || (q > p && out == b) || (p == q && out == min(a,b))"),
         assertion=("(p >= q && out == a) || (q >= p && out == b)",
                    "(p > q && out == a) || (q > p && out == b) || (p == q && out == a.min(b))")),
)

RESULTS = (
    Case("Wrong cap", "x", ("clamp(x,0,99)", "clamp(x,0,100)"),
         ("x.clamp(0,99)", "x.clamp(0,100)"), "E34",
         rule=("spec(x) = out == clamp(x,0,100)",) * 2,
         assertion=("out == x.clamp(0,100)",) * 2),
    Case("Excluded endpoint", "lo, x, hi",
         ("int(lo < x <= hi)", "int(lo <= x <= hi)"),
         ("i64::from(lo < x && x <= hi)", "i64::from(lo <= x && x <= hi)"), "E34",
         rule=("spec(lo,x,hi) = out == int(lo <= x <= hi)",) * 2,
         assertion=("out == i64::from(lo <= x && x <= hi)",) * 2),
)
CASES = ARITHMETIC + HYGIENE + TIES + RESULTS
