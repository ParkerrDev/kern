"""Offline experiments. Only publish a result after checking the captured inputs."""
from hashlib import sha256
from pathlib import Path
import re
import shutil
import struct

if __package__:
    from . import data as kn
else:
    import data as kn

HERE = Path(__file__).resolve().parent
CROSS = kn.KERN.with_name("kern-cross")
TARGETS = ("x86_64", "aarch64")
METHODS = ("enumerate", "genetic", "random")
require, run = kn.require, kn.run


def fingerprint(label, data):
    return kn.vector(label+"_sha256", struct.unpack(">8I", sha256(data).digest()))


def capture(path, dest):
    data = kn.read(path)
    dest.write_bytes(data)
    return data.decode("ascii")


def compile_pair(path, folder, *flags):
    pair = []
    for arch in TARGETS:
        exe = folder / arch
        run(CROSS, "build", path, "--target", arch, *flags, "-o", exe)
        pair.append(exe)
    return pair


def exercise(pair, *args, data=b""):
    output = run(pair[0], *args, data=data, timeout=10)
    require(output == run(shutil.which("qemu-aarch64-static") or "qemu-aarch64", pair[1], *args, data=data, timeout=10),
            "target disagreement")
    return output


def frontier(points):
    """Keep all ties at nondominated coordinates, minimize every dimension."""
    return [int(not any(a != b and all(x <= y for x, y in zip(a, b, strict=True))
                        for a in points)) for b in points]


def design(args, work, out):
    source = capture(args.file, out/"objective.kn")
    run(kn.KERN, "check", out/"objective.kn")
    if not re.search(r"\bfn\s+secondary\s*\(", source):
        source += "\nfn secondary(i) = i-i\n"
    if not re.search(r"\bfn\s+value\s*\(", source):
        source += "\nfn value(i) = i\n"
    program = out/"experiment.kn"
    program.write_text(source+"\n"+(HERE/"design.kn").read_text())
    pair = compile_pair(program, work, "--io", "--opt")
    method = METHODS.index(args.method)
    request = struct.pack("<3Q", method, args.budget, args.seed)
    result = exercise(pair, data=request)
    trials, valid, winner = [], {}, None
    for line in result.splitlines():
        i, ok, cost, extra, best, n, value = map(int, line.split())
        require(0 <= i < n and ok in (0, 1), "invalid index or feasibility")
        if not method:
            require(i == len(trials), "missing enumeration")
        if ok:
            valid[i] = cost, extra
            if winner is None or valid[i] < valid[winner]:
                winner = i
        require(best == (winner or 0), "ranking disagreement")
        trials.append((i, ok, cost, extra, best if winner is not None else -1, value))
    require(trials and len(trials) == (min(args.budget, n) if not method else args.budget),
            "incomplete experiment")
    distinct = len(set(t[0] for t in trials))
    text = kn.record("design", dict(method=method, seed=args.seed, budget=args.budget,
                     domain=n, visits=len(trials), distinct=distinct, exhaustive=int(distinct == n),
                     feasible=len(valid), winner=winner if winner is not None else -1))
    if valid:
        # Sort once for the two-dimensional skyline, including exact ties.
        floor = None
        pareto = []
        for c, d, i in sorted((c, d, i) for i, (c, d) in valid.items()):
            if floor is None or d < floor or (c, d) == pareto[-1][1:]:
                pareto.append((i, c, d))
                floor = d
        text += kn.chunks("frontier", ("id", "cost", "secondary"), pareto)
    text += kn.chunks("trials", ("id", "feasible", "cost", "secondary", "best", "value"), trials)
    return text, winner is not None


def arguments(commands):
    for name, help_text in (
        ("design", "optimize a pure Metal Lang objective over a finite domain"),
        ("refine", "feed failed proofs back into genetic search"),
        ("solve", "synthesize a pure function from a fixed output specification"),
        ("improve", "prove and measure alternatives to an existing program"),
        ("benchmark", "time checked functions on a Metal Lang table of expected answers"),
        ("laws", "discover and independently check properties of a function"),
    ):
        p = commands.add_parser(name, help=help_text)
        p.add_argument("file", type=Path)
        p.add_argument("-o", "--output", type=Path, required=True)
        p.add_argument("--budget", type=int, default=256 if name == "design" else 32)
        if name == "design":
            p.add_argument("--method", choices=METHODS, default="enumerate")
            p.add_argument("--seed", type=int, default=1)
        elif name == "refine":
            p.set_defaults(budget=10000)
            p.add_argument("--spec", type=Path, required=True)
            p.add_argument("--rounds", type=int, default=4)
            p.add_argument("--holdout", type=Path)
            p.add_argument("--loss", type=Path)
            p.add_argument("--policy", type=Path)
            p.add_argument("--seed", type=int, default=1)
        elif name == "benchmark":
            p.set_defaults(budget=100000)
            p.add_argument("--spec", type=Path, required=True)
            p.add_argument("--cases", type=Path, required=True)
            p.add_argument("--against", type=Path)
            p.add_argument("--blocks", type=int, default=20)
        elif name == "solve":
            p.add_argument("--sketch", type=Path, help="fn main with integer holes h0 to h7")
            p.add_argument("--holdout", type=Path)
        elif name == "improve":
            p.add_argument("--spec", type=Path, required=True)
            p.add_argument("--proposal", type=Path, action="append", default=[])
            p.add_argument("--holdout", type=Path)
            p.add_argument("--goal", choices=("bytes", "tokens", "source", "custom"), default="bytes")
            p.add_argument("--rank", type=Path, help="pure eligible and rank functions")
            p.add_argument("--tokenizer", type=Path, help="trusted Python with tiktoken 0.14.0")


def experiment(args, work):
    if __package__:
        from . import solver, optimize, evolve, learn, shape
    else:
        import solver, optimize, evolve, learn, shape
    limit = {"shape": 4096, "evolve": 20000, "learn": 4096, "benchmark": 10000000, "design": 4096, "refine": 10000000}.get(args.command, 256)
    require(1 <= args.budget <= limit, "invalid budget")
    require(1 <= getattr(args, "seed", 1) < 2**63, "invalid seed")
    out = work/"publish"
    out.mkdir()
    action = dict(shape=shape.shape, evolve=evolve.evolve, learn=learn.learn, design=design, solve=solver.solve, laws=solver.laws, refine=solver.refine,
                  improve=optimize.improve, benchmark=optimize.benchmark)
    text, ok = action[args.command](args, work, out)
    text += kn.record("verdict", {"accepted": int(ok), "budget": args.budget})
    for label, path in (("compiler", kn.KERN), ("cross", CROSS)):
        text += fingerprint(label, path.read_bytes())
    modules = ("cli.py", "data.py", "design.kn", "encoding.py", "engine.kn", "lab.py",
               "optimize.py", "policy.py", "solver.py")
    if args.command == "shape":
        modules += ("shape.kn", "shape.py", "aero.py", "loft.py")
    if args.command in ("evolve", "learn"):
        modules += ("breed.py", "evolve.py", "learn.py", "graph.py", "vector.kn")
    text += fingerprint("tools", b"".join(sha256((HERE/name).read_bytes()).digest() for name in modules))
    if solver.Z3.is_file():
        text += fingerprint("solver", solver.Z3.read_bytes())
    for path in sorted(out.glob("*.kn")):
        text += fingerprint(path.stem.replace(".", "_"), path.read_bytes())
    report = out/"run.kn"
    report.write_text(text)
    run(kn.KERN, "check", report, "--no-solver")
    out.rename(args.output)
    if args.command == "shape" and args.brief:
        text = (args.output/"winner.kn").read_text() if ok else ""
    print(text, end="")
    return 0 if ok else 1
