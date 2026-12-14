"""Counterexample-guided synthesis. SMT proposes. Only Kern can certify."""
import itertools
import json
from pathlib import Path
import re
import subprocess

if __package__:
    from . import lab
else:
    import lab

kn, require, run = lab.kn, lab.require, lab.run
IDENT = r"[a-zA-Z_]\w*"
HEADER = rf"({IDENT}(?:\s*,\s*{IDENT})*)"
INT = r"(\d+|\(- \d+\))"
HOLE = r"\bh[0-7]\b"
Z3 = kn.KERN.parent/".venv/bin/z3"
if not Z3.is_file():
    Z3 = Path("/usr/bin/z3")


def clean(text):
    return re.sub(r"(?:#|//)[^\n]*", "", text).strip()


def signature(text, declaration=r"fn\s+main"):
    found = re.search(rf"\b{declaration}\s*\(\s*{HEADER}\s*\)", clean(text))
    require(found, "expected a signature with one or more unrestricted integer parameters")
    return re.split(r"\s*,\s*", found[1])


def check(path, *flags):
    try:
        p = subprocess.run([kn.KERN, "--json", "check", path, *flags],
                           capture_output=True, timeout=15)
    except subprocess.TimeoutExpired:
        return 999, {}
    if not p.returncode:
        require(json.loads(p.stderr)["success"] is True, "missing proof status")
        return 0, {}
    try:
        error = json.loads(p.stderr)
        code = int(error["code"].removeprefix("E"))
        require(code > 0, "invalid diagnostic")
    except (ValueError, KeyError, TypeError):
        return 998, {}
    model = re.findall(r"\(define-fun v_(\w+) \(\) Int\s+"+INT+r"\)", error.get("model") or "")
    return code, {name: number(value) for name, value in model}


def number(value):
    return int(value.replace("(- ", "-").rstrip(")"))


def integer(value):
    return str(value) if value >= 0 else f"(- {-value})"


def relation(spec, names, work):
    # Extract only the consequent of the exact-output obligation. Refuse
    # unknown compiler formats. This affects proposals, never the final proof.
    stub = work/"stub.kn"
    expr = names[0]
    for arg in names[1:]:
        expr = f"min({expr},{arg})"
    stub.write_text(f"fn main({','.join(names)}) = {expr}\n")
    smt = run(kn.KERN, "smt", stub, "--spec", spec).decode()
    head = "(assert (not (=> true (=> (= v_out (Fv_main "+" ".join("v_"+a for a in names)+")) "
    matches = [s[len(head):-4] for s in smt.splitlines() if s.startswith(head) and s.endswith("))))")]
    require(len(matches) == 1, "unrecognized exact-output obligation")
    return matches[0]


def sketches(width):
    names = list("xyzt"[:width])
    if width == 1:
        yield names, "x"
        yield names, "clamp(x,h0,h1)"
        yield names, "if x<h0 { h1 } else { h2 }"
        yield names, "bit(x,h0)"
        yield names, "if h0<=x<=h1 { h2*x+h3 } else { h4 }"
    elif width == 2:
        for expr in ("min(x,y)", "max(x,y)", "int(x==y)", "int(x<y)", "bit(x,y)",
                     "if x<h0 { y } else { x }", "clamp(max(x,y),h0,h1)",
                     "if h0<=min(x,y) && max(x,y)<=h1 { min(max(x,y)-min(x,y),h2) } else { 0 }"):
            yield names, expr
    elif width == 3:
        for order in itertools.permutations(names):
            a, b, c = order
            for expr in (f"min(max({a},{b}),{c})", f"median({a},{b},{c})",
                         f"if {a}>h0 {{ {b} }} else {{ {c} }}"):
                yield names, expr
    else:
        raise ValueError("provide a sketch for four or more inputs")


def sketch(path):
    text = clean(path.read_text())
    match = re.fullmatch(rf"fn\s+main\s*\(\s*{HEADER}\s*\)\s*=\s*(.+)", text, re.S)
    require(match and not re.search(r"\b(?:fn|task|axiom|raw|law|never)\b", match[2]),
            "expected a single pure fn main sketch")
    return signature(text), match[2]


def constraints(names, expr, holes, work):
    path = work/"open.kn"
    path.write_text(f"fn main({','.join(names+holes)}) = {expr}\n")
    smt = run(kn.KERN, "smt", path).decode().replace("(check-sat)", "")
    require(smt.rstrip().splitlines()[-1].startswith("(define-fun Fv_main "), "unsupported sketch")
    for h in holes:
        smt += f"(declare-const {h} Int)\n(assert (fits {h}))\n"
    for lo, hi in re.findall(r"clamp\([^,]+,\s*(h[0-7]),\s*(h[0-7])\)", expr):
        smt += f"(assert (<= {lo} {hi}))\n"
    return smt


def propose(base, holes, cases, blocked, names, rule):
    script = [base]
    probes = list(cases)
    if holes:
        probes += [(v,)*len(names) for v in (-2**63, 0, 2**63-1)]
        if len(names) == 2:
            probes += [(0, v) for v in (-2**63, -1, 1, 2**63-1)]
            for v in sorted({abs(x) for row in cases for x in row if abs(x) < 2**63}):
                probes.extend([(v, -v), (v, 0), (-v, 0)])
    for inputs in dict.fromkeys(probes):
        values = list(map(integer, inputs))
        args = " ".join(values+holes)
        bindings = " ".join(f"(v_{k} {v})" for k, v in zip(names, values, strict=True))
        script.append(f"(assert (let ({bindings} (v_out (Fv_main {args}))) {rule}))")
    for values in blocked:
        equal = " ".join(f"(= {k} {integer(v)})" for k, v in values.items())
        script.append(f"(assert (not (and {equal})))")
    script.append("(check-sat)")
    if holes:
        script.append("(get-value ("+" ".join(holes)+"))")
    result = subprocess.run([Z3, "-in", "-smt2"], input="\n".join(script).encode(),
                            capture_output=True, timeout=10)
    reply = result.stdout.decode()
    if reply.startswith("unsat\n"):
        return None
    require(result.returncode == 0 and reply.startswith("sat\n"), "unresolved sketch constraints "+reply[:180])
    values = {k: number(v) for k, v in re.findall(r"\((h[0-7]) "+INT+r"\)", reply)}
    require(set(values) == set(holes), "incomplete hole assignment")
    return values


def replay(pair, width, holdout, out):
    samples = [tuple([v]*width) for v in (-2**63, -1, 0, 1, 2**63-1)]
    samples += [tuple(int(i == j) for i in range(width)) for j in range(width)]
    for inputs in dict.fromkeys(samples):
        lab.exercise(pair, *map(str, inputs))
    if not holdout:
        return 0
    data = kn.read(holdout)
    (out/"holdout.kn").write_bytes(data)
    rows = kn.samples(data)
    require(1 <= len(rows) <= 4096 and all(len(r) == width+1 for r in rows), "bad holdout shape")
    for row in rows:
        actual = lab.exercise(pair, *map(str, row[:-1]))
        require(actual == f"{row[-1]}\n".encode(), "holdout failed after selection")
    return len(rows)


def solve(args, work, out):
    spec = out/"spec.kn"
    params = signature(lab.capture(args.file, spec), "spec")
    rule = relation(spec, params, work)
    templates = sketches(len(params))
    if args.sketch:
        lab.capture(args.sketch, out/"sketch.kn")
        templates = [sketch(out/"sketch.kn")]
    trials, cases, counter, accepted, skipped = [], [], [], False, 0
    for index, (names, expr) in enumerate(templates):
        require(len(names) == len(params) and not any(re.fullmatch(HOLE, v) for v in names),
                "invalid sketch parameters")
        holes = sorted(set(re.findall(HOLE, expr)))
        base = constraints(names, expr, holes, work)
        blocked = []
        while len(trials) < args.budget and len(blocked) < (args.budget if args.sketch else 8):
            values = propose(base, holes, cases, blocked, params, rule)
            if values is None:
                skipped += 1
                break
            blocked.append(values)
            body = re.sub(HOLE, lambda m: "("+str(values[m[0]])+")", expr)
            path = out/f"trial{len(trials)}.kn"
            path.write_text(f"fn main({','.join(names)}) = {body}\n")
            code, model = check(path, "--spec", spec)
            trials.append((index, len(cases), code))
            if code == 0:
                pair = lab.compile_pair(path, work, "--spec", spec)
                held = replay(pair, len(params), args.holdout, out)
                (out/"winner.kn").write_bytes(path.read_bytes())
                accepted = True
                break
            if code == 34 and all(p in model for p in params) and "out" in model:
                witness = tuple(model[p] for p in params)
                require(witness not in cases, "proposal repeated a refuted input")
                cases.append(witness)
                counter.append((len(trials)-1, *witness, model["out"]))
            elif code != 32:
                break
            if not holes:
                break
        if accepted or len(trials) == args.budget:
            break
    text = kn.record("synthesis", dict(proposals=len(trials), ruled_out=skipped,
                     witnesses=len(cases), holdout=held if accepted else 0))
    if trials:
        text += kn.table("trials", ("sketch", "constraints", "error"), trials)
    if counter:
        text += kn.table("refuted", ["trial", *(f"x{i}" for i in range(len(params))), "actual"], counter)
    return text, accepted

def hypotheses(width):
    if width == 1:
        return [
            ("stable", "x", "main(main(x))==main(x)"),
            ("inverse", "x", "main(main(x))==x"),
            ("nonnegative", "x", "main(x)>=0"),
            ("rising", "x,y", "x>y || main(x)<=main(y)"),
            ("even", "x", "x==(-9223372036854775807-1) || main(x)==main(-x)"),
            ("origin", "", "main(0)==0"),
        ]
    if width == 2:
        return [
            ("symmetric", "x,y", "main(x,y)==main(y,x)"),
            ("associative", "x,y,z", "main(main(x,y),z)==main(x,main(y,z))"),
            ("idempotent", "x", "main(x,x)==x"),
            ("diagonal", "x", "main(x,x)==0"),
            ("nonnegative", "x,y", "main(x,y)>=0"),
            ("between", "x,y", "min(x,y)<=main(x,y)<=max(x,y)"),
        ]
    if width == 3:
        return [
            ("symmetric", "x,y,z", "main(x,y,z)==main(z,y,x)"),
            ("majority", "x,y", "main(x,y,x)==x"),
            ("middle", "x,y,z", "main(x,y,z)==median(x,y,z)"),
            ("diagonal", "x", "main(x,x,x)==0"),
        ]
    raise ValueError("law discovery supports one to three inputs")


def laws(args, work, out):
    path = out/"program.kn"
    names = signature(lab.capture(args.file, path))
    run(kn.KERN, "check", path)
    trials, passed = [], []
    for i, (name, params, expr) in enumerate(hypotheses(len(names))[:args.budget]):
        law = f"law {name}({params}) = {expr}\n"
        trial = out/f"trial{i}.kn"
        trial.write_text(law)
        code, model = check(path, "--strict", "--laws", trial)
        if not code:
            passed.append(law)
        trials.append((i, code, *(model.get(k, 0) for k in "xyz"),
                       sum(1 << j for j, k in enumerate("xyz") if k in model)))
    if passed:
        (out/"laws.kn").write_text("".join(passed))
        run(kn.KERN, "check", path, "--strict", "--laws", out/"laws.kn")
    return kn.table("hypotheses", ("id", "error", "x", "y", "z", "present"), trials), bool(passed)


def answer(spec, params, inputs, rule, work):
    # The specification is independent of the evolved source. A satisfying
    # answer is a training hint only. A final E69 still rejects non-uniqueness.
    prelude = run(kn.KERN, "smt", work/"stub.kn", "--spec", spec).decode().split("(push)", 1)[0]
    bindings = " ".join(f"(v_{k} {integer(v)})" for k, v in zip(params, inputs, strict=True))
    query = prelude+f"""(declare-const v_out Int)
(assert (fits v_out))
(assert (let ({bindings}) {rule}))
(check-sat)
(get-value (v_out))
"""
    reply = run(Z3, "-in", "-smt2", data=query.encode(), timeout=10).decode()
    match = re.fullmatch(r"sat\s+\(\(v_out "+INT+r"\)\)\s*", reply)
    require(match, "unresolved training answer")
    return number(match[1])


def refine(args, work, out):
    from types import SimpleNamespace
    if __package__:
        from . import cli
    else:
        import cli
    require(1 <= args.rounds <= 64 and args.budget >= 2*args.rounds, "invalid round budget")
    spec = out/"spec.kn"
    names = signature(lab.capture(args.spec, spec), "spec")
    rule = relation(spec, names, work)
    lab.capture(args.file, out/"initial.kn")
    examples = cli.examples(out/"initial.kn")
    width = len(names)
    require(width == len(examples[0])-1, "specification width mismatch")
    metric = "custom" if args.loss else "absolute"
    loss = lab.capture(args.loss, out/"loss.kn").encode() if args.loss else None
    if args.policy:
        lab.capture(args.policy, out/"policy.kn")
    exe, engine = cli.build_engine(work, loss, out/"policy.kn" if args.policy else None, metric)
    history, counter, start, accepted, tested = [], [], None, False, 0
    for i in range(args.rounds):
        count = args.budget//args.rounds+int(i < args.budget % args.rounds)
        settings = SimpleNamespace(budget=count, random=False, start=start, seed=args.seed+i,
                                   length=12, resume=None)
        program, loss, record = cli.select(exe, examples, settings, dict(inputs=width, metric=metric))
        path = out/f"trial{i}.kn"
        path.write_text(program.source())
        start = out/f"genes{i}.kn"
        start.write_text(kn.vector("kgp1", (width, *program.tokens)))
        code, model = check(path, "--spec", spec)
        history.append((i, count, len(examples), loss, record["counters"]["evaluations"], code))
        if not code:
            pair = lab.compile_pair(path, work, "--spec", spec)
            training = cli.replay(exe, pair[0], program, examples, metric)
            require(training["mismatches"] == 0 and training["loss"] == loss,
                    "specification and training labels disagree")
            tested = replay(pair, width, args.holdout, out)
            if tested:
                development = {r[:-1] for r in examples}
                require(all(r[:-1] not in development for r in kn.samples((out/"holdout.kn").read_bytes())),
                        "holdout overlaps development")
            (out/"tokens.kn").write_bytes(start.read_bytes())
            (out/"winner.kn").write_bytes(path.read_bytes())
            accepted = True
            break
        if code != 34 or len(examples) >= 4096 or not all(k in model for k in names+["out"]):
            break
        inputs = tuple(model[k] for k in names)
        if any(abs(v) > cli.LIMIT for v in inputs):
            break
        wanted = answer(spec, names, inputs, rule, work)
        require(abs(wanted) <= cli.LIMIT and wanted != model["out"], "unusable counterexample")
        counter.append((i, *inputs, model["out"], wanted))
        if not any(r[:-1] == inputs for r in examples):
            examples.append((*inputs, wanted))
    text = cli.fingerprint("engine", engine)
    text += kn.record("refinement", {"seed": args.seed, "rounds": args.rounds,
                     "attempts": sum(r[1] for r in history), "holdout": tested})
    text += kn.table("rounds", ("id", "attempts", "samples", "loss", "evaluations", "error"), history)
    if counter:
        text += kn.table("refuted", ["trial", *(f"x{i}" for i in range(width)),
                         "actual", "expected"], counter)
    return text, accepted
