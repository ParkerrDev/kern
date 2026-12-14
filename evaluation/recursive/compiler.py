"""Bootstrap a private compiler with a synthesized index for the selector table."""

from itertools import product

from evaluation.selfhost import bootstrap
from synthesis import data as kn, graph as g
from synthesis.policy import change
from . import search

FLAGS = tuple(product(range(2), repeat=2))
# Match semantics on the entire flag domain, regardless of graph spelling.
LOWER = {tuple(op(a, b) for a, b in FLAGS): name for name, op in
         (("and", int.__and__), ("or", int.__or__), ("xor", int.__xor__))}
RULE = """spec(a,b) = out==if -1000000<=a<=1000000 && -1000000<=b<=1000000 {
  if a>b { a } else { b }
} else { 0 }
"""


def compress(values, indices):
    """Compaction is permitted only for indistinguishable columns in all 16 rows."""
    kn.require(len(values) == 64 and len(indices) == 4 and set(indices) == {0, 1},
               "bad selector dimensions")
    slots = {}
    for i, value in enumerate(values):
        key = 2 * (i // 4) + indices[i % 4]
        kn.require(slots.setdefault(key, value) == value, "conflicting selector entries")
    return bytes(slots[k] for k in range(32))


def generate(values, indices):
    kn.require(indices in LOWER, "no exact flag lowering")
    instruction = LOWER[indices]
    source = bootstrap.lower(compress(values, indices))
    source = change(source, "lea eax,[rcx+rax*2]", instruction + " eax,ecx")
    return change(source, "[.Lselect_policy+rdx*4+rax]", "[.Lselect_policy+rdx*2+rax]")


def link(folder, source, name):
    path = folder / (name + ".s")
    path.write_text(source)
    exe = folder / name
    obj = folder / "compiler.o"
    kn.run("as", "--64", path, "-o", obj)
    kn.run("ld", "-z", "noexecstack", obj, "-o", exe)
    return exe


def indices_for(compiler, folder, node):
    path = folder / "index" / "winner.kn"
    kn.require(path.read_text() == g.source(node, 2), "index source drift")
    exe = folder / "indexer"
    kn.run(compiler, "build", path, "--spec", folder / "index" / "spec.kn", "-o", exe)
    indices = tuple(int(kn.run(exe, str(a), str(b))) for a, b in FLAGS)
    kn.require(indices in LOWER, "index lowering disagrees")
    return indices


def regress(folder, stage):
    path = folder / "test.kn"
    total = 0
    for op, a, b in product(("==", "!=", "<", "<=", ">", ">="), ("x", "y", "0"), ("x", "y", "-3")):
        path.write_text(f"fn main(x,y) = if x{op}y {{ {a} }} else {{ {b} }}\n")
        bootstrap.compare(path, folder, stage)
        total += 1
    for name in ("clamp", "sensors", "sum", "prices", "vote-bits"):
        bootstrap.compare(bootstrap.ROOT / "examples" / (name + ".kn"), folder, stage)
        total += 1
    for path in (g.ROOT / "engine.kn", folder.parent / "columns.kn"):
        bootstrap.compare(path, folder, stage, "--io", "--opt")
        total += 1
    return total


def index(folder, worker, rule, ops):
    rows = [(a, b, int(bool(a or b))) for a, b in FLAGS]
    return search.solve(folder, worker, rows, RULE, 1, rule, ops)


def rebuild(folder, compiler, worker, rule, ops):
    folder.mkdir()
    (folder / ".venv").symlink_to(bootstrap.ROOT / ".venv", target_is_directory=True)
    node, counts = index(folder / "index", worker, rule, ops)
    kn.require(node is not None, "no selector index proved")
    values = bootstrap.table(compiler, folder)
    reference = link(folder, bootstrap.lower(values), "full")
    images = []
    for name in ("first", "second"):
        indices = indices_for(compiler, folder, node)
        table = bootstrap.table(compiler, folder)
        kn.require(table == values, "compiler changed decision table")
        compiler = link(folder, generate(table, indices), name)
        images.append(compiler.read_bytes())
    kn.require(images[0] == images[1], "unstable compiler bootstrap")
    kn.require(bootstrap.table(compiler, folder) == values, "stage two changed selector")
    cases = regress(folder, compiler)
    kn.require(len(images[-1]) <= reference.stat().st_size, "larger experimental compiler")
    result = (counts[1], len(values), len(compress(values, indices)),
              reference.stat().st_size, len(images[-1]), cases)
    return compiler, result
