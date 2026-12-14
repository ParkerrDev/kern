"""Check whether pointwise Kern laws uniquely determine the output of main."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import z3

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 1 << 63
VARIABLE = r"v_[A-Za-z0-9_]+"
PRELUDE = {"fits", "mag", "k_min", "k_max", "k_median", "quot", "k_rem"}
CHALLENGE = re.compile(r"\(assert \(not \(=> true (.+)\)\)\)")
MAIN = re.compile(r"(?<![\w])Wv_main(?![\w])")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def compile_laws(program, laws):
    # Use the same immutable input bytes for both commands. Never run the program.
    with TemporaryDirectory() as tmp:
        src, external = Path(tmp)/"program.kn", Path(tmp)/"laws.kn"
        src.write_bytes(program)
        external.write_bytes(laws)
        for action in ("check", "smt"):
            command = [ROOT/"kern", action, src, "--strict", "--laws", external]
            result = subprocess.run(command, cwd=ROOT, capture_output=True, timeout=30)
            require(result.returncode == 0, result.stderr.decode(errors="replace").replace(tmp + "/", "").strip())
        return result.stdout.decode()


def obligations(script):
    """Read only the strict challenges and the premises in their enclosing scopes."""
    header = []
    scopes = []
    laws = []
    arity = None
    for line in script.splitlines():
        if line == "(push)":
            scopes.append([])
        elif line == "(pop)":
            require(scopes, "unbalanced solver scopes")
            scopes.pop()
        elif line.startswith("(declare-fun Uv_main "):
            match = re.fullmatch(r"\(declare-fun Uv_main \(((?: Int)*)\) Int\)", line)
            require(match and arity is None, "expected one signed integer entry point")
            arity = len(match[1].split())
        elif line.startswith("(define-fun Wv_main "):
            require(arity is not None, "missing challenge signature")
        elif MAIN.search(line):
            match = CHALLENGE.fullmatch(line)
            require(arity is not None and len(scopes) == 2 and not scopes[-1] and match,
                    "unexpected challenge layout")
            laws.append((tuple(scopes[0]), match[1]))
        elif scopes:
            scopes[-1].append(line)
        elif line.startswith("(define-fun ") and line.split()[1] in PRELUDE:
            header.append(line)
    require(not scopes and laws and arity is not None, "no complete external challenge")
    return "\n".join(header), arity, laws


def pointwise(scope, body, inputs, output):
    variables, premises = [], []
    for line in scope:
        declaration = re.fullmatch(rf"\(declare-const ({VARIABLE}) Int\)", line)
        if declaration:
            variables.append(declaration[1])
        elif line.startswith("(assert ") and line.endswith(")"):
            premises.append(line[8:-1])
        else:
            require(line == "(check-sat)", "expected integer parameters and pointwise conditions")
    require(len(variables) == len(inputs) == len(set(variables)), "one law parameter per input required")
    # A permutation is valid when every occurrence uses exactly that permutation.
    # Emit a local definition so each law's names stay bound in its own scope.
    if inputs:
        calls = re.findall(rf"\(Wv_main((?: {VARIABLE})+)\)", body)
        require(calls and len(set(calls)) == 1, "expected one argument tuple per law")
        order = calls[0].split()
        require(sorted(order) == sorted(variables), "expected each parameter exactly once")
        term = body.replace("(Wv_main" + calls[0] + ")", output)
    else:
        order = []
        term = MAIN.sub(output, body)
    require(not MAIN.search(term), "nested or computed argument")
    require("(let " not in term and all("(let " not in p for p in premises), "unsupported local binder")
    bindings = " ".join(f"({name} {arg})" for name, arg in zip(order, inputs, strict=True))
    def assertion(formula):
        return f"(assert (let ({bindings}) {formula}))" if bindings else f"(assert {formula})"

    guard = f"(and true {' '.join(premises)})"
    return assertion(f"(=> {guard} {term})"), assertion(guard)


def query(script):
    header, arity, laws = obligations(script)
    inputs = [f"input_{i}" for i in range(arity)]
    names = inputs + ["first", "second"]
    lines = [header]
    for name in names:
        lines.extend([f"(declare-const {name} Int)", f"(assert (fits {name}))"])
    declarations = "\n".join(lines)
    guards = []
    for scope, term in laws:
        for name in ("first", "second"):
            predicate, guard = pointwise(scope, term, inputs, name)
            lines.append(predicate)
        guards.append(guard)
    lines.append("(assert (< first second))")
    text = "\n".join(lines) + "\n"
    # No function from the implementation is in scope. Missing helpers or
    # implementation-dependent conditions must fail before the solver runs.
    try:
        constraints = z3.parse_smt2_string(text)
        active = z3.parse_smt2_string(declarations + "\n" + "\n".join(guards))
    except z3.Z3Exception as exc:
        raise ValueError("laws and premises must use only inputs, main and built-ins") from exc
    return text, constraints, names, list(active)[-len(guards):]


def analyze(program, laws, emit=False):
    text, constraints, names, guards = query(compile_laws(program, laws))
    if emit:
        return text + "(check-sat)\n", 0
    solver = z3.Solver()
    solver.set(timeout=3000)
    solver.add(constraints)
    status = solver.check()
    require(status != z3.unknown, "inconclusive solver result")
    result = dict(status="unique" if status == z3.unsat else "ambiguous", laws=len(guards),
                  arity=len(names)-2, domain="i64", solver=z3.get_version_string(),
                  program_sha256=sha256(program).hexdigest(), laws_sha256=sha256(laws).hexdigest(),
                  query_sha256=sha256((text + "(check-sat)\n").encode()).hexdigest())
    if status == z3.sat:
        model = solver.model()
        values = [model.eval(z3.Int(name), model_completion=True).as_long() for name in names]
        require(all(-LIMIT <= x < LIMIT for x in values) and values[-2] < values[-1], "invalid model")
        applicable = [i for i, g in enumerate(guards, 1) if z3.is_true(model.eval(g, model_completion=True))]
        result.update(inputs=values[:-2], outputs=values[-2:], applicable=applicable,
                      reason="multiple outputs" if applicable else "uncovered input")
    return result, int(status == z3.sat)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", type=Path)
    parser.add_argument("--laws", type=Path, required=True)
    parser.add_argument("--smt", action="store_true", help="emit the uniqueness query for separate checking")
    args = parser.parse_args()
    try:
        data, status = analyze(args.program.read_bytes(), args.laws.read_bytes(), args.smt)
    except (OSError, ValueError, subprocess.TimeoutExpired, z3.Z3Exception) as exc:
        print(json.dumps(dict(status="unverified", reason=str(exc))), file=sys.stderr)
        return 2
    print(data if args.smt else json.dumps(data), end="" if args.smt else "\n")
    return status


if __name__ == "__main__":
    sys.exit(main())
