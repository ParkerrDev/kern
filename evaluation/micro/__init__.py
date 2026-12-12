"""Public functional kernel fixtures. No machine-proof or acceptance authority."""

from hashlib import sha256
import json
from pathlib import Path
from struct import unpack

from .generate import expand
from .oracle import answer, OK

ROOT = Path(__file__).resolve().parent
CATALOG = ROOT.parent / "catalog" / "benchmark_suites.json"
PIN = "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d"
SUITES = ("BS-MICRO", "BS-ASM")


def digest(data):
    return sha256(data).hexdigest()


def summary(data):
    return dict(bytes=len(data), sha256=digest(data))


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def catalog(path=CATALOG):
    raw = path.read_bytes()
    if digest(raw) != PIN:
        raise ValueError("expected the v0.1.0 suite catalog")
    return [c for c in json.loads(raw)["cases"] if c["suite_id"] in SUITES]


def relation(operation, first, second):
    """Check the relation between two outputs without calling the reference."""
    if first[:1] != OK or second[:1] != OK or len(first) != len(second):
        return False
    a, b = first[1:], second[1:]
    if operation == "byte_copy":
        return all(x + y == 255 for x, y in zip(a, b))
    if operation == "byte_compare":
        return unpack("<q", a)[0] == -unpack("<q", b)[0]
    if operation == "integer_parse":
        return all(a[i:i+8] == b[len(b)-8-i:len(b)-i] for i in range(0, len(a), 8))
    if operation == "stable_sort":
        return all((x == y if i % 8 < 4 else x + y == 255)
                   for i, (x, y) in enumerate(zip(a, b)))
    if operation == "hash_map_lookup":
        return all(a[i:i+10] == b[i+5:i+10] + b[i:i+5] for i in range(0, len(a), 10))
    if operation in {"byte_scan", "checked_add_loop", "modular_add_loop"}:
        return first == second
    raise ValueError(operation)


def fixture(case):
    vectors = [(v, answer(v.operation, v.packet)) for v in expand(case)]
    if not vectors or len({v.label for v, _ in vectors}) != len(vectors):
        raise ValueError("empty or duplicate vector")
    if case["core_performance_case"]:
        (original, a), (_, b) = vectors
        if not relation(original.operation, a, b):
            raise ValueError(f"metamorphic check failed for {case['id']}")
    return vectors


def manifest(case, vectors):
    scripts = {f: digest((ROOT / f).read_bytes())
               for f in ("__init__.py", "__main__.py", "generate.py", "oracle.py", "README.md")}
    details = [dict(label=v.label, operation=v.operation,
                    input=summary(v.packet), expected=summary(out)) for v, out in vectors]
    recipe = dict(catalog_sha256=PIN, case=case, protocol="KERNMIC1",
                  scripts=scripts, vectors=details)
    return dict(id=case["id"], status="NOT_RUN", purpose="public-development",
                recipe_sha256=digest(canonical(recipe)), recipe=recipe)


def emit(directory, vectors):
    directory.mkdir()
    for item, _ in vectors:
        with (directory / (item.label + ".in")).open("xb") as file:
            file.write(item.packet)


def check(directory, vectors):
    """Refuse missing, stale, linked, truncated, oversized or incorrect outputs."""
    desired = {v.label + ".out" for v, _ in vectors}
    if directory.is_symlink() or {p.name for p in directory.glob("*.out")} != desired:
        raise ValueError(f"{directory.name}: unexpected output roster")
    for item, expected in vectors:
        path = directory / (item.label + ".out")
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"expected regular output {path.name}")
        with path.open("rb") as file:
            if file.read(len(expected) + 1) != expected:
                raise ValueError(f"{directory.name}/{path.name}: output differs")
