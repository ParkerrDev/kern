"""Bounded rewrite exploration and measurement with a fixed external contract."""
from collections import Counter, deque
from itertools import product
import re
import subprocess

if __package__:
    from . import lab, solver
    from .encoding import Program, FORMS, fields, LIMIT
else:
    import lab, solver
    from encoding import Program, FORMS, fields, LIMIT

kn, require, run = lab.kn, lab.require, lab.run
GOALS = ("bytes", "tokens", "source", "custom")
TOKEN_COUNT = """
import sys
import tiktoken
if tiktoken.__version__ != '0.14.0':
    raise ValueError('expected tiktoken 0.14.0')
enc = tiktoken.get_encoding('o200k_base')
for path in sys.argv[1:]:
    print(len(enc.encode_ordinary(open(path, 'rb').read().decode('ascii'))))
"""


def renderings(p):
    """Lower SSA with optional sharing, guarded saturation fusion and short names."""
    for short, fold, fuse, share in product((True, False), repeat=4):
        args = list("xyzwabcd"[:p.inputs]) if short else [f"x{i}" for i in range(p.inputs)]
        guard = " && ".join(f"-{LIMIT}<={a}<={LIMIT}" for a in args)
        if fold and len(args) == 2:
            a, b = args
            guard = f"-{LIMIT}<=min({a},{b}) && max({a},{b})<={LIMIT}"
        regs = [args[i % p.inputs] for i in range(8)]
        lines = []
        for i, token in enumerate(p.tokens):
            op, dst, a, b, c = fields(token)
            expr = FORMS[op].format(a=regs[a], b=regs[b], c=regs[c], k=(token & 511)-256)
            if fuse and op == 8 and i:
                last, d, *_ = fields(p.tokens[i-1])
                if last in (2, 3, 4) and a == d:
                    expr = f"min(max({raw},-{raw}),{LIMIT})"
            if op in (2, 3, 4):
                raw = f"({regs[a]}{'+-*'[op-2]}{regs[b]})"
            if share and i+1 < len(p.tokens):
                name = f"v{i}"
                if fuse and op in (2, 3, 4) and fields(p.tokens[i+1])[0] == 8:
                    lines.append(f"let {name}={raw[1:-1]};")
                    raw = name
                    regs[dst] = f"clamp({name},-{LIMIT},{LIMIT})"
                else:
                    lines.append(f"let {name}={expr};")
                    regs[dst] = name
            else:
                regs[dst] = expr
            if len(expr) > 8192:
                break
        else:
            body = " ".join(lines+[regs[0]])
            yield f"fn main({','.join(args)}) = if {guard} {{ {body} }} else {{ 0 }}\n"


# These are proposals, never identities the compiler has to trust.
ATOM = r"(?:[a-zA-Z_]\w*|-?\d+)"
RULES = (
    (r"if\s+([^{};]+)\s*\{\s*1\s*\}\s*else\s*\{\s*0\s*\}", r"int(\1)"),
    (rf"min\(max\(({ATOM}),({ATOM})\),({ATOM})\)", r"clamp(\1,\2,\3)"),
    (rf"max\(min\(({ATOM}),({ATOM})\),({ATOM})\)", r"clamp(\1,\3,\2)"),
    (rf"if\s+({ATOM})\s*<\s*({ATOM})\s*{{\s*\1\s*}}\s*else\s*{{\s*\2\s*}}", r"min(\1,\2)"),
    (rf"if\s+({ATOM})\s*>\s*({ATOM})\s*{{\s*\1\s*}}\s*else\s*{{\s*\2\s*}}", r"max(\1,\2)"),
    (rf"({ATOM})\s*<=\s*({ATOM})\s*&&\s*\2\s*<=\s*({ATOM})", r"\1<=\2<=\3"),
    (rf"max\(min\(({ATOM}),({ATOM})\),min\(max\(\1,\2\),({ATOM})\)\)", r"median(\1,\2,\3)"),
    (rf"\b({ATOM})\s*(?:[+-]\s*0|\*\s*1)\b", r"\1"),
    (rf"(?:min|max)\(({ATOM}),\1\)", r"\1"),
)


def constants(clean):
    # Extract the most frequent long literal. Include the definition in the score.
    found = re.fullmatch(r"(fn main\([^()]+\)\s*=\s*)(.*)", clean.strip())
    if not found or re.search(r"\bn\b", clean):
        return
    body = found[2]
    items = Counter(re.findall(r"\b[0-9]{4,}\b", body))
    for literal, count in items.most_common(2):
        if count >= 2:
            compact = re.sub(rf"\b{literal}\b", "n", body)
            yield found[1]+"{ let n="+literal+"; "+compact+" }\n"


def rewrites(text):
    clean = " ".join(solver.clean(text).split())+"\n"
    yield clean
    yield from constants(clean)
    yield re.sub(r"\s*([,;{}=+*/<>])\s*", r"\1", clean).rstrip()+"\n"
    for pattern, replacement in RULES:
        yield re.sub(pattern, replacement, clean)
    for m in re.finditer(rf"let\s+(\w+)\s*=\s*({ATOM});", clean):
        yield clean[:m.start()] + re.sub(rf"\b{m[1]}\b", m[2], clean[m.end():])


def proposals(args, original, out):
    yield 0, 0, original
    for path in args.proposal:
        yield 0, 1, kn.read(path).decode("ascii")
    try:
        p = Program.parse(original)
    except ValueError:
        pass
    else:
        (out/"tokens.kn").write_text(kn.vector("kgp1", [p.inputs, *p.tokens]))
        for text in renderings(p):
            yield 0, 2, text


def explore(args, original, out):
    seen, queue = set(), deque()
    seeds = proposals(args, original, out)
    while len(seen) < args.budget:
        item = next(seeds, None)
        if item is None:
            if not queue:
                break
            parent, base = queue.popleft()
            batch = ((parent, 3, s) for s in rewrites(base))
        else:
            batch = (item,)
        for parent, method, src in batch:
            if src in seen or len(seen) >= args.budget:
                continue
            i = len(seen)
            seen.add(src)
            if len(src) < 16384 and method != 1:
                queue.append((i, src))
            yield i, parent, method, src


def score(args, out, records):
    tokenizer = args.tokenizer
    if args.goal in ("tokens", "custom") and not tokenizer:
        tokenizer = lab.HERE.parent/".venv/bin/python"
    counts = [-1]*len(records)
    if tokenizer:
        paths = [out/f"trial{i}.kn" for i in records]
        counts = list(map(int, run(tokenizer, "-I", "-c", TOKEN_COUNT, *paths).split()))
        require(len(counts) == len(paths) and min(counts) > 0, "bad tokenizer result")
    metrics = [(*sizes, n) for sizes, n in zip(records.values(), counts, strict=True)]
    if args.rank:
        text = lab.capture(args.rank, out/"rank.kn")
        run(kn.KERN, "check", out/"rank.kn")
        text += "\n"+kn.table("measures", ("x", "a", "s", "t"), metrics)
        body = """
        var i=0;
        while i<len(measures) {
          let x=measures_x[i];
          let a=measures_a[i];
          let s=measures_s[i];
          let t=measures_t[i];
          number(1,eligible(x,a,s,t)); byte(1,32);
          number(1,rank(x,a,s,t)); byte(1,10);
          i=i+1;
        }"""
        scores = kn.materialize(text, body, pure=True)
        require(len(scores) == len(records) and all(ok in (0, 1) for ok, _ in scores),
                "invalid custom eligibility or score")
    else:
        scores = [(1, dict(bytes=x+a, tokens=t, source=s)[args.goal]) for x, a, s, t in metrics]
    require(scores[0][0], "incumbent must be eligible")
    winner = min((value, i) for i, (ok, value) in zip(records, scores, strict=True) if ok)[1]
    skyline = lab.frontier([m for m, (ok, _) in zip(metrics, scores) if ok])
    front = iter(skyline)
    rows = [(i, *m, ok, value, next(front) if ok else 0)
            for i, m, (ok, value) in zip(records, metrics, scores, strict=True)]
    if winner:
        # Prefer a nondominated rendering among equally priced improvements.
        winner = min((r[-2], -r[-1], r[0]) for r in rows if r[-3])[2]
    return winner, kn.table("scores", ("id", "x86", "arm", "source", "tokens", "eligible",
                                       "cost", "pareto"), rows)


def improve(args, work, out):
    require((args.goal == "custom") == bool(args.rank), "use --rank with --goal custom")
    require(len(args.proposal) < args.budget, "budget includes the incumbent and all proposals")
    original = kn.read(args.file).decode("ascii")
    spec = out/"spec.kn"
    names = solver.signature(lab.capture(args.spec, spec), "spec")
    trials, records, counter, binaries = [], {}, [], {}
    for i, parent, method, src in explore(args, original, out):
        path = out/f"trial{i}.kn"
        path.write_text(src)
        code, model = solver.check(path, "--spec", spec, "--order")
        if not code:
            folder = work/str(i)
            folder.mkdir()
            try:
                pair = lab.compile_pair(path, folder, "--spec", spec, "--order")
            except (ValueError, subprocess.TimeoutExpired):
                code = 997
            else:
                binaries[i] = pair
                records[i] = (*(exe.stat().st_size for exe in pair), len(src))
        if code == 34 and all(p in model for p in names) and "out" in model:
            counter.append((i, *(model[p] for p in names), model["out"]))
        trials.append((i, parent, method, code))
        require(i or not code, f"incumbent failed independent verification ({code})")
    winner, text = score(args, out, records)
    held = solver.replay(binaries[winner], len(names), args.holdout, out)
    (out/"winner.kn").write_bytes((out/f"trial{winner}.kn").read_bytes())
    text += kn.table("trials", ("id", "parent", "method", "error"), trials)
    if counter:
        text += kn.table("refuted", ["id", *(f"x{i}" for i in range(len(names))), "actual"], counter)
    decision = dict(goal=GOALS.index(args.goal), attempts=len(trials), verified=len(records),
                    winner=winner, improved=int(winner != 0), holdout=held)
    return kn.record("decision", decision)+text, True


def timed_task(path, rows, budget):
    source = path.read_text()
    width = len(rows[0])-1
    require(1 <= width <= 32 and width == len(solver.signature(source)), "benchmark width mismatch")
    header = [f"arg{i}" for i in range(width)]+["wanted"]
    columns = kn.table("benchdata", header, rows)
    arguments = ",".join(f"benchdata_{key}[i]" for key in header[:-1])
    # The checked source contains no task. Only this fixed harness receives I/O authority.
    return re.sub(r"\bmain\b", "benchCall", source)+"\n"+columns+f"""
task {{
  proc main() {{
    var runIndex=0;
    while runIndex<{budget} {{
      var i=0;
      while i<len(benchdata) {{
        if benchCall({arguments})!=benchdata_wanted[i] {{
          fail("benchmark answer mismatch");
        }}
        i=i+1;
      }}
      runIndex=runIndex+1;
    }}
    number(1,runIndex); byte(1,10);
    return 0;
  }}
}}
"""


def benchmark(args, work, out):
    from time import monotonic_ns
    from statistics import median
    require(2 <= args.blocks <= 100 and args.blocks % 2 == 0, "choose 2 to 100 even blocks")
    spec = out/"spec.kn"
    lab.capture(args.spec, spec)
    lab.capture(args.cases, out/"cases.kn")
    rows = kn.samples((out/"cases.kn").read_bytes())
    require(1 <= len(rows) <= 256 and args.budget*len(rows) <= 100000000, "invalid benchmark size")
    expected = f"{args.budget}\n".encode()
    programs = [args.file]+([args.against] if args.against else [])
    binaries, sizes = [], []
    for i, src in enumerate(programs):
        folder = work/str(i)
        folder.mkdir()
        path = out/f"program{i}.kn"
        lab.capture(src, path)
        pair = lab.compile_pair(path, folder, "--spec", spec, "--order")
        sizes.append([i, *(p.stat().st_size for p in pair)])
        for row in rows:
            require(lab.exercise(pair, *map(str, row[:-1])) == f"{row[-1]}\n".encode(),
                    "benchmark answer mismatch")
        task = out/f"benchmark{i}.kn"
        task.write_text(timed_task(path, rows, args.budget))
        exe = folder/"batch"
        run(kn.KERN, "build", task, "--io", "--opt", "-o", exe)
        require(run(exe, timeout=10) == expected, "warmup failed")
        binaries.append(exe)
    records = []
    for block in range(args.blocks):
        for position, i in enumerate(range(len(binaries))[::(-1 if block % 2 else 1)]):
            begin = monotonic_ns()
            output = run(binaries[i], timeout=10)
            end = monotonic_ns()
            require(output == expected and end > begin, "invalid benchmark run")
            records.append((block, position, i, end-begin))
    summary = [[*s, int(median(t for _, _, k, t in records if k == s[0]))] for s in sizes]
    text = kn.record("benchmark", {"blocks": args.blocks, "cases": len(rows),
                     "calls": len(rows)*args.budget, "warmups": 1})
    text += kn.table("programs", ("id", "x86", "arm", "median_ns"), summary)
    text += kn.table("samples", ("block", "position", "id", "wall_ns"), records)
    return text, True
