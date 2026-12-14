"""Public BS-BUILD plans. No plan or development run confers gate status."""

from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCK = HERE / "plans.json"
VERSION = "KERN-BUILD2"
PROFILES = {"fast": (), "optimized": ("--opt",)}
PINS = {
    "benchmark_suites.json": "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d",
    "requirements.json": "3f38b074dd5f63a27210708b91f58ea922ba182995dd4982e7979006d55fb920",
    "metrics.json": "484f97acf10b69778f8cc478af194fe78b3bb84755f472a2ef0c54a3f3b2f59b",
}
CHECKS = {"lgrep": 126, "lls": 55, "lfind": 138, "lfetch": 90}
EDITS = {
    "lgrep": ("normalize", "codes[i]=i+32;", "codes[i]=32+i;"),
    "lls": ("before", "if names[a+i]<names[b+i]", "if names[b+i]>names[a+i]"),
    "lfind": ("step", "if a==63 || a==c", "if a==c || a==63"),
    "lfetch": ("lower", "if c>=65 && c<=90 { return c+32; }",
               "if c>=65 && c<=90 { return 32+c; }"),
}
STATES = {
    "no_change": "retain validated artifact, same sources, invoke check and build again",
    "local_edit": "retain validated artifact, change exactly one body, recheck and rebuild",
    "clean_app": "fresh tree, no application artifacts, preassemble declared transport dependencies",
}
GAPS = {
    "cold_deps": "The HTTP client lacks source builds for the solver, TLS libraries and libc.",
    "contract_edit": "No preauthorized public contract change or affected-client proof validation.",
    "dependency_update": "No frozen compatible dependency pair and semantic closure validator.",
    "proof_only": "No frozen change to a proof with the same theorem and a verified final manifest.",
    "target_switch": "No target-evidence reuse policy or native second-target validation in this harness.",
}
GLOBAL_GAPS = [
    "Independent M0 custody, exact project equivalence and comparator baselines remain open.",
    "This host and its thread budget have no H1 qualification.",
    "Some pure helpers have laws. No complete utility proofs or independent proof-discovery trace.",
    "Focused behavior controls cover a subset of the full independent contract.",
    "The fast and optimized profiles lack independent equivalence and acceptance approval.",
]
NETWORK = ("host", "output", "transport")
LOADER = "/lib64/ld-linux-x86-64.so.2"
SOLVER_SHA = "da6ff4e0768c4deb4fff02b9feb77d7f0a300fcef85dccb96dff896330e874fa"


def sha(data):
    return sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(obj):
    return sha(canonical(obj))


def pinned(name):
    data = (HERE.parent / "catalog" / name).read_bytes()
    if sha(data) != PINS[name]:
        raise ValueError(f"changed v0.1.0 catalog {name}")
    return json.loads(data)


def source(program):
    return f"utilities/{program}.kn"


def oracle(program):
    return f"tests/{program}.py"


def project_files(program):
    names = [source(program), oracle(program)]
    if program == "lfetch":
        names.extend(f"native/net/{part}-x86_64.s" for part in NETWORK)
        names.append("src/crc.inc")
    return names


def read(name):
    path = ROOT / name
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"missing or linked fixture {name}")
    return path.read_bytes()


def edit(program, raw):
    procedure, old, new = EDITS[program]
    if raw.count(old.encode()) != 1:
        raise ValueError(f"expected one edit anchor in {program}")
    offset = raw.index(old.encode())
    head = raw[:offset].rsplit(b"\n  proc ", 1)[-1]
    if not head.startswith(procedure.encode() + b"("):
        raise ValueError(f"edit escaped {procedure}")
    return raw[:offset] + new.encode() + raw[offset + len(old):]


def project(program):
    inputs = {name: sha(read(name)) for name in project_files(program)}
    body, before, after = EDITS[program]
    changed = edit(program, read(source(program)))
    return dict(inputs=inputs, checks=CHECKS[program], solver_sha256=SOLVER_SHA if program == "lfetch" else None,
                edit=dict(procedure=body, before=before,
                after=after, result_sha256=sha(changed)))


def commands(program, profile, state=None):
    from . import cold, proof_edit
    artifact = "build/" + program
    module = "build/lfetch.x86_64.ktm" if program == "lfetch" else artifact
    flags = ["--io", "--net" if program == "lfetch" else "--no-solver"]
    if program in ("lgrep", "lfind"):
        flags.append("--workers")
    flags.extend(PROFILES[profile])
    dependencies = []
    phases = [
        ["check", ["./kern", "check", source(program), *flags]],
        ["compile", ["./kern", "build", source(program), *flags, "-o", module]],
    ]
    if state == proof_edit.STATE:
        if program != proof_edit.PROGRAM:
            raise ValueError("unsupported proof edit")
        phases.extend(proof_edit.PHASES)
    if program == "lfetch":
        for part in NETWORK:
            stem = f"{part}-x86_64"
            step = ["assemble_" + part, ["as", "--64", f"native/net/{stem}.s", "-o", f"build/{stem}.o"]]
            (phases if part == "host" else dependencies).append(step)
        phases.append(["link", ["ld", "-t", "-pie", "-z", "noexecstack", "-z", "relro", "-z", "now",
                                "--dynamic-linker", LOADER, "-o", artifact,
                                *(f"build/{part}-x86_64.o" for part in NETWORK), "-lssl", "-lcrypto", "-lc"]])
    else:
        phases.append(["audit", ["./kern", "audit", artifact]])
    phases.append(["oracle", ["python", "-I", "-B", oracle(program), artifact]])
    if state == cold.STATE:
        if program not in cold.PROGRAMS or dependencies:
            raise ValueError("unsupported cold dependency closure")
        phases = cold.PHASES + phases
    return dict(prebuild=dependencies, phases=phases)


def shape_plan(parameters):
    """Deterministic abstract units only. There is no surrogate source workload."""
    count = parameters["semantic_units"]
    shape = parameters["shape"]
    h = sha256()
    for i in range(count):
        if shape == "deep_dependency":
            predecessor = i - 1
        elif shape == "contract_fanout":
            predecessor = 0 if i else -1
        elif shape in ("flat_modules", "generic_specialization"):
            predecessor = -1
        else:
            raise ValueError(shape)
        h.update(f"{shape} {i} {predecessor}\n".encode())
    return dict(unit_graph_sha256=h.hexdigest(), units=count, executable_source=None,
                note="Abstract topology only. Missing frozen source projects and validation oracles.")


def plan(case, projects, gates):
    from . import cold, proof_edit
    p = case["parameters"]
    program = p.get("program")
    state = p["build_state"]
    gaps = []
    detail = {}
    if "shape" in p:
        detail = shape_plan(p)
        gaps.append(detail["note"])
    elif program == "four_tool_workspace":
        detail = dict(projects={name: digest(value) for name, value in projects.items()},
                      requested_workers=p["workers"])
        gaps.append("No source-cold workspace and verified worker scheduler.")
    elif program in projects:
        detail = dict(program=program, project_sha256=digest(projects[program]))
        profile = p["optimization_profile"]
        if profile not in PROFILES:
            raise ValueError("unexpected optimization profile")
        if state == cold.STATE and program in cold.PROGRAMS:
            detail["compiler_sources"] = cold.inputs()
        elif state == proof_edit.STATE and program == proof_edit.PROGRAM:
            detail["proof"] = proof_edit.plan()
        elif state not in STATES:
            gaps.append(GAPS[state])
        if not gaps:
            start = proof_edit.START if state == proof_edit.STATE else STATES.get(state, cold.START)
            detail.update(development_state=start, commands=commands(program, profile, state),
                          actual_profile=profile, target="x86_64-linux-gnu")
    else:
        raise ValueError(case["id"])
    value = dict(version=VERSION, catalog=case, targets=gates.get(case["id"], []),
                 status="BLOCKED", development="blocked" if gaps else "runnable",
                 development_blockers=gaps, acceptance_blockers=GLOBAL_GAPS, details=detail)
    return dict(value, plan_sha256=digest(value))


def expand():
    suites = pinned("benchmark_suites.json")
    requirements = pinned("requirements.json")
    metrics = pinned("metrics.json")
    cases = [c for c in suites["cases"] if c["suite_id"] == "BS-BUILD"]
    if [c["id"] for c in cases] != [f"BS-BUILD-{n:04}" for n in range(1, 81)]:
        raise ValueError("incomplete build catalog")
    targets = [t for t in requirements["targets"] if t["id"] in ("M1-NOOP", "M1-EDIT", "M1-CLEAN")]
    gates = {}
    for target in targets:
        selector = target["selector"]
        for cid in selector["case_ids"]:
            gates.setdefault(cid, []).append(target["id"])
    if len(gates) != 20:
        raise ValueError("incomplete M1 build gate selectors")
    projects = {name: project(name) for name in CHECKS}
    plans = [plan(c, projects, gates) for c in cases]
    meta = dict(version=VERSION, catalogs=PINS, projects=projects,
                suite=next(s for s in suites["suites"] if s["id"] == "BS-BUILD"),
                target_selectors={t["id"]: t["selector"] for t in targets},
                build_metrics=[m["id"] for m in metrics["metrics"] if m["category"] == "BLD"],
                harness={f: sha((HERE / f).read_bytes())
                         for f in ("__init__.py", "__main__.py", "runner.py", "trace.py", "verify.py", "cold.py", "proof_edit.py", "lfetch.smt2")})
    return meta, plans


def inventory(meta, plans):
    cells = [{**{key: p["catalog"][key] for key in ("id", "name", "scope")},
              "development": p["development"], "plan_sha256": p["plan_sha256"]} for p in plans]
    return dict(**meta, cells=cells)


def checked():
    meta, plans = expand()
    if inventory(meta, plans) != json.loads(LOCK.read_bytes()):
        raise ValueError("stale plans, inspect --inventory against evaluation/builds/plans.json")
    return meta, plans
