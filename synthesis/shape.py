"""Evaluate loft genomes with Kern, a numerical model or an explicit local simulator."""
from pathlib import Path
import select
import struct
import subprocess
import tempfile

if __package__:
    from . import aero, data as kn, lab, loft, solver
else:
    import aero
    import data as kn
    import lab
    import loft
    import solver

require = kn.require
LIMIT = 2**63-1


def arguments(commands):
    p = commands.add_parser("shape", help="synthesize a closed 3D mesh")
    p.add_argument("file", type=Path, help="Metal Lang wing, body or params with a vary table")
    p.add_argument("--generator", type=Path, help="pure Metal Lang program defining vertices and faces")
    p.add_argument("-o", "--output", type=Path, required=True)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--budget", type=int, default=256)
    p.add_argument("--brief", action="store_true", help="print only the accepted recipe, keep run.kn on disk")
    p.add_argument("--method", choices=lab.METHODS, default="genetic")
    objectives = p.add_mutually_exclusive_group()
    objectives.add_argument("--goal", type=Path, help="pure Metal Lang cost function over mesh measurements")
    objectives.add_argument("--judge", type=Path, help="trusted executable taking OBJ and Metal Lang paths")
    p.add_argument("--confirm", type=Path, help="additional independent executable with veto power")
    p.add_argument("--timeout", type=int, default=15, help="seconds per simulator call (1 to 300)")
    p = commands.add_parser("mesh", help="expand a fixed recipe or a specific trial to OBJ")
    p.add_argument("file", type=Path)
    p.add_argument("--generator", type=Path)
    p.add_argument("--id", type=int, help="mixed-radix index from a shape search")
    p.add_argument("-o", "--output", required=True, type=Path)


def export(args):
    model = loft.Recipe.read(kn.read(args.file))
    index = model.grid()[1] if args.id is None else args.id
    generator = kn.read(args.generator).decode("ascii") if args.generator else None
    mesh = loft.mesh(model.decode(index), generator)
    mesh.measure(audit=True)
    with args.output.open("x") as f:
        f.write(mesh.obj())


def external(tool, work, model, mesh, timeout):
    # A tool is named only on the command line, never by the evolving data.
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        obj, shape = Path(tmp)/"model.obj", Path(tmp)/"model.kn"
        obj.write_text(mesh.obj())
        shape.write_text(model.encode())
        with tempfile.TemporaryFile() as stream:
            result = subprocess.run([tool, obj, shape], cwd=tmp, stdin=subprocess.DEVNULL,
                                    stdout=stream, timeout=timeout, check=False)
            require(result.returncode == 0, f"{tool.name} exited {result.returncode}")
            stream.seek(0)
            raw = stream.read(129)
    require(0 < len(raw) <= 128, "invalid simulator response size")
    fields = raw.split()
    require(len(fields) == 3 and all(field.isdigit() for field in fields),
            "expected three unsigned integers: feasible cost secondary")
    ok, cost, secondary = map(int, fields)
    require(ok in (0, 1) and max(cost, secondary) <= LIMIT, "invalid simulator scores")
    return ok, cost, secondary


def objective(args, recipe, work, out):
    if args.goal:
        path, exe = out/"goal.kn", work/"cost"
        names = solver.signature(lab.capture(args.goal, path))
        require(set(names) <= {"volume", "skin", "length", "width", "height"},
                "use volume, skin, length, width or height in fn main")
        kn.run(kn.KERN, "build", path, "-o", exe)

        def score(model, mesh):
            facts = mesh.measure()
            value = int(kn.run(exe, *(str(facts[k]) for k in names)))
            return int(value >= 0), max(0, value), 0

        return score
    if args.judge:
        return lambda model, mesh: external(args.judge, work, model, mesh, args.timeout)
    require(recipe.kind == "wing", "this recipe requires --goal or --judge")
    span, area = recipe.values[:2]
    require(4 <= span**2/area <= 30, "use an external model outside aspect ratios 4 to 30")
    return lambda model, mesh: (1, aero.drag(model), 0)


def evaluate(recipe, i, score, analytic, generator):
    model = recipe.decode(i)
    if analytic:
        return score(model, None)
    mesh = loft.mesh(model, generator)
    if not mesh.fits:
        return 0, 0, 0
    return score(model, mesh)


def response(worker):
    require(select.select([worker.stdout], [], [], 10)[0], "geometry search worker timed out")
    raw = worker.stdout.readline(32)
    require(raw.endswith(b"\n"), "geometry worker ended early")
    return int(raw)


def search(args, recipe, work, score, analytic, generator):
    sizes, start, count = recipe.grid()
    require(sizes, "supply a vary table for search or use synth mesh")
    method = lab.METHODS.index(args.method)
    visits = min(count, args.budget) if not method else args.budget
    source = work/"search.kn"
    text = kn.vector("settings", (args.seed, count, visits, method, start))
    source.write_text(text + kn.vector("radix", sizes) + (lab.HERE/"shape.kn").read_text())
    exe = work/"experiment"
    kn.run(kn.KERN, "build", source, "--io", "--opt", "-o", exe)
    cache, trials, best = {}, [], None
    with subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
        try:
            for j in range(visits):
                i = response(worker)
                require(0 <= i < count and (method or i == j), "invalid geometry index")
                require(not method or j or i == start, "missing reference design")
                hit = i in cache
                if not hit:
                    cache[i] = evaluate(recipe, i, score, analytic, generator)
                ok, cost, extra = cache[i]
                if ok and (best is None or (cost, extra) < cache[best][1:]):
                    best = i
                trials.append((i, ok, cost, extra, best if best is not None else -1, int(hit)))
                worker.stdin.write(struct.pack("<3Q", ok, cost, extra))
                worker.stdin.flush()
            require(response(worker) == (-1 if best is None else best), "winner disagrees with worker")
            require(worker.wait(timeout=5) == 0, "geometry worker failed")
        finally:
            if worker.poll() is None:
                worker.kill()
    return trials, cache, best


def frontier(cache):
    rows = []
    for cost, extra, i in sorted((a, b, i) for i, (ok, a, b) in cache.items() if ok):
        if not rows or extra < rows[-1][2] or (cost, extra) == rows[-1][1:]:
            rows.append((i, cost, extra))
    return kn.chunks("frontier", ("id", "cost", "secondary"), rows)


def validate(args, recipe, best, cache, score, analytic, work, out, generator):
    model = recipe.decode(best)
    encoded = model.encode()
    reproduced = loft.Recipe.read(encoded.encode())
    mesh = loft.mesh(model, generator)
    facts = mesh.measure(audit=True)
    obj = mesh.obj()
    require(mesh.fits and loft.mesh(reproduced, generator).obj() == obj, "mesh replay failed")
    require(score(reproduced, mesh) == cache[best], "winning score changed on replay")
    report = kn.record("measurements", dict(**facts, vertices=len(mesh.vertices), faces=len(mesh.faces)))
    passed = True
    if analytic:
        start = recipe.grid()[1]
        before, after = aero.drag(recipe, 64), aero.drag(model, 64)
        report += kn.record("lifting", dict(reference=start, coarse=aero.drag(recipe), fine=before,
                                            chosen=cache[best][1], replay=after))
        passed = after <= before
    if args.confirm:
        ok, cost, extra = external(args.confirm, work, reproduced, mesh, args.timeout)
        report += kn.record("confirmation", dict(feasible=ok, cost=cost, secondary=extra))
        passed = passed and bool(ok)
    if passed:
        (out/"winner.kn").write_text(encoded)
        (out/"winner.obj").write_text(obj)
        report += lab.fingerprint("mesh", obj.encode())
    return report, passed


def shape(args, work, out):
    require(1 <= args.timeout <= 300, "invalid simulator timeout")
    raw = kn.read(args.file)
    recipe = loft.Recipe.read(raw)
    (out/"input.kn").write_bytes(raw)
    tools = {}
    for key in ("judge", "confirm"):
        tool = getattr(args, key)
        if tool:
            tool = tool.resolve(strict=True)
            require(tool.is_file(), "expected a simulator executable")
            setattr(args, key, tool)
            tools[key] = lab.fingerprint(key, tool.read_bytes())
    require((recipe.kind == "params") == bool(args.generator), "list params requires --generator")
    generator = lab.capture(args.generator, out/"generator.kn") if args.generator else None
    analytic = not (args.goal or args.judge)
    score = objective(args, recipe, work, out)
    trials, cache, best = search(args, recipe, work, score, analytic, generator)
    _, start, count = recipe.grid()
    text = kn.record("geometry", dict(method=lab.METHODS.index(args.method), seed=args.seed,
                     domain=count, reference=start, visits=len(trials), unique=len(cache),
                     feasible=sum(v[0] for v in cache.values()), exhaustive=int(len(cache) == count),
                     proposed=best if best is not None else -1))
    text += kn.chunks("trials", ("id", "ok", "cost", "secondary", "best", "cached"), trials)
    text += frontier(cache)
    passed = False
    if best is not None:
        checked, passed = validate(args, recipe, best, cache, score, analytic, work, out, generator)
        text += checked
    for key, digest in tools.items():
        require(digest == lab.fingerprint(key, getattr(args, key).read_bytes()), "simulator changed")
        text += digest
    return text, passed
