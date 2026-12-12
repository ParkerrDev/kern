"""BS-NUM public development controls. The acceptance ledger remains untouched."""

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from . import generate, oracle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CATALOG = HERE.parent / "catalog/benchmark_suites.json"
PIN = "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d"
LOCK = HERE / "fixtures.json"
VERSION = "KERN-NUM1"
TRAP = b"kern: task failed (I/O, range or overflow)\n"


def digest(data):
    return sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")


def catalog(path=CATALOG):
    raw = path.read_bytes()
    if digest(raw) != PIN:
        raise ValueError("expected the original v0.1.0 benchmark catalog")
    cases = [c for c in json.loads(raw)["cases"] if c["suite_id"] == "BS-NUM"]
    if [c["id"] for c in cases] != [f"BS-NUM-{i:04d}" for i in range(1, 17)]:
        raise ValueError("incomplete numerical catalog")
    return cases


@dataclass(frozen=True)
class Fixture:
    request: bytes
    expected: bytes
    extra: dict

    def identity(self, case):
        info = dict(id=case["id"], name=case["name"], catalog_row_sha256=digest(canonical(case)),
                    rows=self.expected.count(b"\n"), input_size=len(self.request),
                    input_sha256=digest(self.request), output_size=len(self.expected),
                    output_sha256=digest(self.expected), **self.extra)
        return dict(info, fixture_sha256=digest(canonical([VERSION, info])))


def expand(case):
    p = case["parameters"]
    request = bytearray()
    expected = bytearray()
    details = {}
    if "width" in p:
        width, signed = p["width"], p["signedness"] == "signed"
        request.extend(generate.line(width, int(signed)))
        counts = [0] * 7
        for row in generate.integer_inputs(width, signed, p["seed"]):
            request.extend(generate.line(*row))
            expected.extend(generate.line(oracle.integer(width, signed, *row)))
            counts[row[0] - 1] += 1
        details["operations"] = dict(zip(("add", "sub", "mul", "div", "shl", "shr", "cast"), counts))
        if width == 64 and signed:
            details["direct_probes"] = direct_probes()
    elif p["scenario"] == "clock_rollback":
        request.extend(generate.line(0, 0))
        for op, *args in generate.clock_inputs():
            request.extend(generate.line(op, *args))
            expected.extend(generate.line(oracle.clock(*args)))
    elif p["scenario"] == "rare_extreme_input":
        counts = dict(normal=0, rare=0, injected=0)
        for label, *args in generate.sensor_inputs():
            counts[label] += 1
            request.extend(generate.line(label, *args))
            expected.extend(generate.line(oracle.sensor(*args)))
        details.update(labels=counts, seed=6602)
    else:
        counts = {}
        for bits in (32, 64):
            binary = oracle.Binary(bits)
            count = 0
            for op, *args in generate.float_inputs(p["scenario"], bits):
                request.extend(generate.line(bits, op, *(generate.hexadecimal(bits, a) for a in args)))
                result = binary.evaluate(op, *args)
                expected.extend(generate.line(generate.hexadecimal(bits, result)))
                count += 1
            counts[f"binary{bits}"] = count
        details["formats"] = counts
    if not request or not expected:
        raise ValueError("empty numerical fixture")
    return Fixture(bytes(request), bytes(expected), details)


def direct_probes():
    probes = []
    for row in generate.direct_inputs():
        value = oracle.integer(64, True, *row)
        trap = isinstance(value, str)
        probes.append(dict(stdin=(b"0 1\n" + generate.line(*row)).decode(),
                           stdout="" if trap else generate.line(value).decode(),
                           stderr=TRAP.decode() if trap else "", exit=2 if trap else 0))
    return probes


def provenance():
    sources = {file: digest((HERE / file).read_bytes())
               for file in ("__init__.py", "generate.py", "oracle.py")}
    return dict(version=VERSION, catalog_sha256=PIN, public_only=True, sources=sources)


def inventory():
    return dict(**provenance(), cases=[expand(c).identity(c) for c in catalog()])


def checked_fixtures(cases):
    actual = json.loads(LOCK.read_bytes())
    index = actual.pop("cases")
    if actual != provenance() or [c["id"] for c in index] != [c["id"] for c in catalog()]:
        raise ValueError("numerical fixture source or case list changed")
    for case in cases:
        fixture = expand(case)
        expected = next(c for c in index if c["id"] == case["id"])
        if fixture.identity(case) != expected:
            raise ValueError(f"{case['id']} fixture changed")
        yield case, fixture
