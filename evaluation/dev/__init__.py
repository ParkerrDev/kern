"""Public tooling controls. The catalog suite is BS-TOOL and its metrics include MET-DEV."""

from hashlib import sha256
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = HERE / "fixtures.json"
VERSION = "KERN-TOOL1"
REFERENCE = "219665f7ab4c6ba1cae1a41f32005f0d8c364d98"
CATALOG = "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d"
METRICS = "484f97acf10b69778f8cc478af194fe78b3bb84755f472a2ef0c54a3f3b2f59b"
PACKAGE = "2214d5dcedbb57809daee2c31e2324b62d48b9e5932e24230d6bb4fc7b420937"
PROGRAMS = ("lgrep", "lls", "lfind", "lfetch")
ARCHES = ("x86_64", "aarch64")
BINARIES = ("kern", "kern-cross", "kernfmt", "kern-locate")
SCRIPTS = ("tests/format.py", "tests/editor.py", "tests/debugger.py")
PROTOCOL = {
    "clean_install": "Three independent private installs with a pinned solver. Run the installed compiler.",
    "offline_build": "Use installed tools and the locked Makefile to build all four utilities without external networking.",
    "documented_examples": "Check or execute the pinned public Kern fences with explicit outcomes.",
    "formatter_idempotence": "Run the repository formatter corpus and require identical second formatting.",
    "editor_diagnostics": "Compare code, path, cause line and empty output on seven invalid inputs per target.",
    "editor_definitions": "Run the public symbols reader on pure and task sources for both targets.",
    "debugger_stack": "Replay the batch GDB session and locate the caller and callee.",
    "debugger_locals": "Observe the callee argument and live local at source line four.",
    "debugger_breakpoint": "Break on the mapped instruction, resume and require exit 42.",
    "lockfile_tamper": "Reject one digest mutation with the original and then a replaced detached checksum.",
    "source_roundtrip": "Compare source tokens, comments and target bytes before and after formatting.",
    "independent_reproduction": "Requires separately controlled reproduction and its raw evidence.",
}
GAPS = {
    "clean_install": "An x86-64 host and fresh prefixes cannot demonstrate a native AArch64 installation.",
    "offline_build": "The AArch64 build uses an external sysroot and the installed cross-compiler.",
    "documented_examples": "The inventory covers fenced Kern code in README and docs. Full public API coverage is open.",
    "formatter_idempotence": "The formatter runs on x86-64 only.",
    "editor_diagnostics": "Structured errors expose cause lines. Column spans and an agent repair study remain open.",
    "editor_definitions": "The protocol reports declaration sites and types. Reference resolution remains open.",
    "debugger_stack": "One public two-frame fixture. Local ARM debugging uses QEMU.",
    "debugger_locals": "One checked local and argument. Local ARM debugging uses QEMU.",
    "debugger_breakpoint": "Offsets are translated using the map. Local ARM debugging uses QEMU.",
    "lockfile_tamper": "Only the x86-64 packaging path exists.",
    "source_roundtrip": "Compiled outputs cover selected programs. Full semantic equivalence remains open.",
    "independent_reproduction": "No independent evaluator or environment.",
}
ERRORS = [
    ("type", "fn main() = true", "E12"),
    ("condition", "fn main() = if 1 {1} else {0}", "E11"),
    ("unused", "fn main() = { let a=1; 0 }", "E16"),
    ("move", "fn main() = { let a=[1]; let b=a; len(a)+len(b) }", "E18"),
    ("bounds", "fn main(x) = { let a=[1]; a[x] }", "E20"),
    ("overflow", "fn main(x) = x+1", "E30"),
    ("divisor", "fn main(x) = 1/x", "E31"),
]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def digest(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))


def read(name):
    path = ROOT / name
    require(path.is_file() and path.resolve() == path and path.is_relative_to(ROOT),
            f"expected local regular file {name}")
    return path.read_bytes()


def select_source(path):
    """Select a read-only reference checkout or archive for materialization."""
    global ROOT
    ROOT = path.resolve(strict=True)


def pinned(name, pin):
    raw = read(f"evaluation/catalog/{name}.json")
    require(sha(raw) == pin, f"unexpected catalog {name}")
    return json.loads(raw)


def package_files():
    raw = read("packaging/kern.lock")
    require(sha(raw) == PACKAGE, "review the package change before refreshing the tooling fixtures")
    require(read("packaging/kern.lock.sha256") == f"{PACKAGE}  packaging/kern.lock\n".encode(),
            "detached package digest changed")
    entries = {}
    for row in raw.decode("ascii").splitlines():
        value, name = row.split("  ")
        require(re.fullmatch(r"[a-f0-9]{64}", value) and name not in entries, "invalid lock row")
        entries[name] = value
    entries.pop("build/arm-templates.bin")
    for path, expected in entries.items():
        require(sha(read(path)) == expected, f"changed package input {path}")
    entries["packaging/kern.lock"] = PACKAGE
    entries["packaging/kern.lock.sha256"] = sha(read("packaging/kern.lock.sha256"))
    return entries


def wheel():
    row, = [r for r in read("packaging/manifest").decode().splitlines() if r.startswith("wheel ")]
    _, name, expected = row.split()
    return name, expected


def snippets():
    paths = [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]
    result = {}
    for path in paths:
        name = str(path.relative_to(ROOT))
        sections = re.findall(rb"^```kern\n(.*?)^```[ \t]*$", read(name), re.M | re.S)
        for i, section in enumerate(sections):
            result[f"{name}#{i}"] = section
    return result


def diagnostics():
    return [dict(label=label, source="# injected cause\n" + "\n" * i + source + "\n", line=i + 2, code=code)
            for i, (label, source, code) in enumerate(ERRORS)]


def catalog():
    source = pinned("benchmark_suites", CATALOG)
    cases = [c for c in source["cases"] if c["suite_id"] == "BS-TOOL"]
    require([c["id"] for c in cases] == [f"BS-TOOL-{i:04d}" for i in range(1, 19)], "wrong tooling cases")
    suite, = [suite for suite in source["suites"] if suite["id"] == "BS-TOOL"]
    return suite, cases


def inventory():
    from .examples import EXPECTED
    suite, cases = catalog()
    metrics = [m["id"] for m in pinned("metrics", METRICS)["metrics"] if m["category"] == "DEV"]
    projects = package_files()
    for name in (*SCRIPTS, *(f"utilities/{p}.kn" for p in PROGRAMS),
                 *(str(p.relative_to(ROOT)) for p in sorted((ROOT / "examples").glob("*.kn")))):
        projects[name] = sha(read(name))
    code = snippets()
    require(set(code) == set(EXPECTED), "review new or removed documentation examples")
    closure = dict(version=VERSION, reference=REFERENCE, catalog_sha256=CATALOG, metrics_sha256=METRICS,
                   suite=suite, dev_metrics=metrics, inputs=projects, wheel=list(wheel()),
                   examples={key: dict(sha256=sha(value), outcomes=EXPECTED[key]) for key, value in code.items()},
                   errors=diagnostics(),
                   harness={f: sha((HERE / f).read_bytes()) for f in
                            ("__init__.py", "__main__.py", "examples.py", "workflows.py", "verify.py")})
    identity = digest(closure)
    cells = []
    for case in cases:
        p = case["parameters"]
        if "task" in p:
            task = p["task"]
            spec, gap = PROTOCOL[task], GAPS[task]
            available = task != "independent_reproduction"
        elif "clean_builds" in p:
            spec = "Compare exact linked utility hashes across three independent clean application trees."
            gap = "The compiler has a single backend and no approved canonical release profile."
            available = True
        else:
            spec = "Require 100 fresh optimized invocations per program on a qualified warm page cache."
            gap = "No optimized backend or approved warm-cache startup environment."
            available = False
        cell = dict(catalog=case, protocol=spec, gap=gap, development="partial" if available else "blocked",
                    acceptance="BLOCKED")
        cells.append(dict(cell, fixture_sha256=digest([identity, cell])))
    return dict(closure, cells=cells)


def checked(live=False):
    data = json.loads(LOCK.read_bytes())
    suite, cases = catalog()
    require(data["suite"] == suite and data["reference"] == REFERENCE and data["version"] == VERSION,
            "wrong tooling fixture revision")
    require(data["inputs"]["packaging/kern.lock"] == PACKAGE, "unexpected toolchain lock")
    require(data["harness"] == {f: sha((HERE / f).read_bytes()) for f in
            ("__init__.py", "__main__.py", "examples.py", "workflows.py", "verify.py")}, "stale harness")
    require([cell["catalog"] for cell in data["cells"]] == cases, "changed tooling case list")
    closure = digest({k: v for k, v in data.items() if k != "cells"})
    for cell in data["cells"]:
        value = {k: v for k, v in cell.items() if k != "fixture_sha256"}
        require(cell["fixture_sha256"] == digest([closure, value]), "changed tooling protocol")
    if live:
        require(data == inventory(), "stale sources, use --source-tree with the pinned archive")
    return data
