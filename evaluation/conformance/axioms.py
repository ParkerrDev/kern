"""Independent public inputs for conditional proofs. No compiler output is an oracle."""
from dataclasses import dataclass
import json

from . import Witness, literal, number
from evaluation.contract import digest, require


@dataclass(frozen=True)
class Reviewed(Witness):
    graph: tuple = ()
    approved: str | None = None


def manifest(source, target, graph):
    """Resolve an explicit directed graph by reachability, independently of bit masks."""
    order, rows = {}, []
    for kind, name, *calls in graph:
        pending, seen = list(calls), set()
        while pending:
            callee = pending.pop()
            if callee not in seen:
                pending.extend(order[callee])
                seen.add(callee)
        rows.append(dict(kind=kind, name=name, direct=[k for k in order if k in calls],
                         closure=[k for k in order if k in seen]))
        if kind == "axiom":
            order[name] = calls
    return dict(schema="kern.assumptions.v1", target=target, foreign=[], source=source, declarations=rows)


def policy(recipe, name, target):
    if "graph" not in recipe:
        return None
    require(recipe["flags"][:2] in (["--policy", "reviewed.json"], ("--policy", "reviewed.json")),
            "missing review input")
    source = recipe["approved"] or recipe["source"]
    graph = recipe["graph"]
    if name == "bare":
        source, graph = recipe["erased"], ()
    # These public sources contain printable ASCII and LF only.
    require(all(c == "\n" or 32 <= ord(c) <= 126 for c in source), "unexpected source byte")
    data = json.dumps(manifest(source, target, graph), separators=(",", ":"))
    return (data.replace("\\n", "\\u000a") + "\n").encode()


def check_policy(recipe, name, target, step):
    data = policy(recipe, name, target)
    if data is not None:
        require(step.get("policy_sha256") == digest(data), "unexpected assumption policy")
    else:
        require("policy_sha256" not in step, "unrequested policy")


def axioms(seed):
    flags = ("--policy", "reviewed.json")
    # Each mutant has a distinct fault. All policy rows are supplied by this
    # recipe even when the expected verification result is a counterexample.
    rules = ("false-law", "reachable-never", "empty-predicate", "empty-intersection",
             "weaker-premise", "missing-reference", "ordinary-requirement", "result-reference",
             "function-guard", "definition", "runtime", "proof-statement", "omitted-policy",
             "unchecked", "stale-helper", "stale-predicate", "stale-claim", "stale-program",
             "hidden-edge", "missing-claim", "phantom-edge", "reversed-order", "sibling-leak",
             "branch-leak")
    for i, rule in enumerate(rules):
        cap = 10 + 1000*i + abs(literal(seed, rule, 1)[0]) % 990
        bare = f"fn main(x) = if x < 0 {{ 0 }} else {{ min(x, {cap}) }}\n"
        helper = f"def top(x):bool = x <= {cap}\n"
        base = bare + helper + "axiom lo(x) = x >= 0\naxiom hi(x) = top(x)\n"
        terms = ("lo(x) && hi(x)", "hi(x) && lo(x)", "lo(x) && hi(x) && lo(x)")
        premise = f"axiom inside(x) = {terms[i%3]}\n"
        claim = "law same(x) assuming inside(x) = main(x) == x\n"
        never = "never moved(x) assuming inside(x) = main(x) != x\n"
        graph = (("axiom","lo"), ("axiom","hi"), ("axiom","inside","lo","hi"),
                 ("law","same","inside"), ("never","moved","inside"))
        source = base + premise + claim + never
        runs = tuple(number(max(0, min(x, cap)), x) for x in (-1, 0, cap, cap+1))
        good = Reviewed(source, flags, runs, erased=bare, graph=graph)
        bad = source
        approved = None
        options = flags
        code = "E99"
        prefix = base + premise
        if rule == "false-law":
            bad, code = source.replace("== x", "< x"), "E34"
        elif rule == "reachable-never":
            bad, code = source.replace("!= x", "== x"), "E35"
        elif rule == "empty-predicate":
            bad, code = source.replace("x >= 0", "x < 0 && x >= 0"), "E37"
        elif rule == "empty-intersection":
            bad, code = source.replace("assuming inside(x)", "assuming inside(x) && x < 0"), "E37"
        elif rule == "weaker-premise":
            bad, code = source.replace("x >= 0", "x >= -1"), "E34"
        elif rule == "missing-reference":
            bad = source.replace("assuming inside(x)", "assuming x == 1")
        elif rule == "ordinary-requirement":
            bad = source.replace("assuming", "req")
        elif rule == "result-reference":
            bad = source.replace("main(x) == x", "inside(x)")
        elif rule == "function-guard":
            bad = prefix + "fn unchecked(x) req inside(x) = x\n"
        elif rule == "definition":
            bad = prefix + "def hidden(x):bool = inside(x)\n"
        elif rule == "runtime":
            bad = prefix + "fn branch(x):bool = inside(x)\n"
        elif rule == "proof-statement":
            bad = prefix + "fn test(x) = { prove inside(x); x }\n"
        elif rule == "omitted-policy":
            yield rule, good, Witness(source, diagnostic="E99")
            continue
        elif rule == "unchecked":
            options, code = flags + ("--no-solver",), "E47"
        elif rule.startswith("stale-"):
            approved = source
            bad = {"stale-helper": source.replace(f"x <= {cap}", f"x < {cap}"),
                   "stale-predicate": source.replace("x >= 0", "x > 0"),
                   "stale-claim": source.replace("== x", ">= x"),
                   "stale-program": source.replace("x < 0", "x <= 0")}[rule]
        elif rule == "hidden-edge":
            graph = (*graph[:2], ("axiom","inside","hi"), *graph[3:])
        elif rule == "missing-claim":
            graph = graph[:-1]
        elif rule == "phantom-edge":
            graph = (*graph[:-1], ("never","moved","inside","lo"))
        elif rule == "reversed-order":
            graph = (graph[1], graph[0], *graph[2:])
        elif rule == "sibling-leak":
            bad, code = source + "law leak(x) = main(x) == x\n", "E34"
            graph += (("law","leak"),)
        elif rule == "branch-leak":
            bad = prefix + "law leak(x) = if true { true } else { inside(x) }\n"
        else:
            raise AssertionError(rule)
        yield rule, good, Reviewed(bad, options, diagnostic=code, graph=graph, approved=approved)


FAMILIES = {"axioms": axioms}
