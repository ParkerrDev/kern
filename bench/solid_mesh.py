"""Compare editable descriptions separately from the mesh and proof they produce."""
import argparse
import csv
import io
import json
import random
import subprocess
import tempfile
from hashlib import sha256
from pathlib import Path

from bench.recount import ENCODINGS
from forms import mesh, solid
from forms.mesh_proof import certificate
from tools.lean_replay import PROOFS, check

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/solid-mesh.csv"
ALMOST_FULL = ("prism 1999999 -1000000 -1000000 1000000 -1000000 1000000 999999 "
               "999999 1000000 -1000000 1000000 at 0 0 -1000000")


def mesh_bodies():
    cases = {p.stem: p.read_text() for p in sorted((ROOT/"forms/solids").glob("*.solid"))}
    cases.update(unit="wedge 1 1 1", full="cube 2000000 at -1000000 -1000000 -1000000",
                 odd=ALMOST_FULL, translated="box 3 7 1 at -1000000 -1000000 999999 tilt 1999997 1999993",
                 maximum="prism 5 " + " ".join(f"{i} {i*i}" for i in range(128)),
                 closing="prism 7 0 0 0 5 6 5 6 2 6 0 0 0")
    rng = random.Random(74391)
    for i in range(48):
        n = rng.randrange(3, 24)
        ring = [(0, 0), (n, 0), *((j, rng.randint(1, 99)) for j in range(n, -1, -1))]
        if i%2:
            ring.reverse()
        start = rng.randrange(len(ring))
        coords = " ".join(f"{x} {y}" for x, y in ring[start:]+ring[:start])
        x, y, z, dx, dy = (rng.randint(-70000, 70000) for _ in range(5))
        cases[f"step{i}"] = f"prism {1+i} {coords} at {x} {y} {z} tilt {dx} {dy}"
    return cases


def compact(value):
    return json.dumps(value, separators=(",", ":"))


def encode_recipe(body):
    # Use the same primitive in both formats. A final array of length
    # 2, 3 or 5 carries tilt, placement or both, without field names.
    base, _, shift = body.partition(" tilt ")
    base, _, position = base.partition(" at ")
    primitive, *args = base.split()
    recipe = [primitive, *map(int, args)]
    pose = [*map(int, position.split()), *map(int, shift.split())]
    if pose:
        recipe.append(pose)
    return recipe


def decode_recipe(recipe):
    kind, *args = recipe
    pose = args.pop() if isinstance(args[-1], list) else []
    x, y, z = pose[:3] if len(pose) >= 3 else (0, 0, 0)
    shift = pose[-2:] if len(pose) in (2, 5) else (0, 0)
    if kind == "prism":
        height, *points = args
        profile = tuple(zip(points[::2], points[1::2], strict=True))
    elif kind in ("cube", "box", "wedge"):
        w, d, height = args*3 if kind == "cube" else args
        profile = ((0, 0), (w, 0), (0, d))
        if kind != "wedge":
            profile = (*profile[:2], (w, d), (0, d))
    else:
        raise ValueError("unknown primitive")
    return solid.Solid(tuple((i+x, j+y) for i, j in profile), height, z, tuple(shift))


def flat_mesh(shape):
    text = compact([[i for row in rows for i in row] for rows in (shape.vertices, shape.faces)])
    vertices, faces = (tuple(zip(values[::3], values[1::3], values[2::3], strict=True))
                       for values in json.loads(text))
    if (vertices, faces) != (shape.vertices, shape.faces):
        raise ValueError("indexed JSON mesh changed")
    return text, mesh.measure(vertices, faces)


def exported(work, body, task):
    src = work/"main.kn"
    src.write_text(f"solid part{{{body}}}\n"+task)
    outputs = []
    for cpu in ("x86_64", "aarch64"):
        image = work/cpu
        subprocess.run([ROOT/"kern-cross", "build", src, "--io", "--no-solver", "--target", cpu,
                        "-o", image], check=True, cwd=ROOT, timeout=10)
        runner = [] if cpu == "x86_64" else ["qemu-aarch64-static"]
        outputs.append(subprocess.check_output([*runner, image], timeout=10).decode("ascii"))
    if outputs[0] != outputs[1]:
        raise ValueError("OBJ output differs across targets")
    return outputs[0]


def representations(work, task, raw):
    shape = solid.parse(raw)
    body = solid.encode(shape)
    prior = solid.encode(shape, relative=False)
    recipe = compact(encode_recipe(body))
    old_recipe = compact(encode_recipe(prior))
    for text, encoded in ((body, recipe), (prior, old_recipe)):
        if solid.parse(text) != shape or decode_recipe(json.loads(encoded)) != shape:
            raise ValueError("construction changed")
    obj = exported(work, body, task)
    if prior != body and exported(work, prior, task) != obj:
        raise ValueError("factoring out the placement changed the native OBJ")
    indexed, numbers = flat_mesh(shape)
    if solid.from_obj(obj) != shape or mesh.parse_obj(obj) != numbers:
        raise ValueError("decoded mesh changed")
    proof = certificate(obj, shape)
    (work/"Certificate.lean").write_text(proof)
    lines = check(work, "Certificate")
    if "'checkedMesh' depends on axioms: [propext, Classical.choice, Quot.sound]" not in lines:
        raise ValueError("unexpected proof dependencies")
    return (("original", "Kern", prior), ("original", "JSON", old_recipe),
            ("construction", "Kern", body), ("construction", "JSON", recipe),
            ("mesh", "OBJ", obj.removesuffix("\n")), ("mesh", "JSON", indexed),
            ("proof", "Lean", proof.removesuffix("\n")))


def report():
    import tiktoken
    if tiktoken.__version__ != "0.14.0":
        raise ValueError("use tiktoken 0.14.0")
    codecs = [tiktoken.get_encoding(name) for name in ENCODINGS]
    table = io.StringIO()
    out = csv.writer(table, lineterminator="\n")
    out.writerow(("case", "stage", "format", "bytes", "sha256", *ENCODINGS))
    source = (ROOT/"examples/mesh.kn").read_text()
    task = source[source.index("task {"):]
    cases = mesh_bodies()
    if len(cases) != 64:
        raise ValueError("expected 64 solids")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        (work/"Geometry.lean").write_bytes((PROOFS/"Geometry.lean").read_bytes())
        check(work, "Geometry", compile_module=True)
        for name, raw in cases.items():
            for stage, fmt, text in representations(work, task, raw):
                data = text.encode()
                out.writerow((name, stage, fmt, len(data), sha256(data).hexdigest(),
                              *(len(codec.encode(text)) for codec in codecs)))
    return table.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = report()
    if args.check:
        if REPORT.read_bytes() != data:
            raise SystemExit("solid mesh report changed")
        print("64 constructions, both native targets, 64 mesh certificates and 448 records agree")
    else:
        REPORT.write_bytes(data)
