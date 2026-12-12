"""Reproducible public BS-CONFORM development recipes. No acceptance oracles."""
from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256

from evaluation.contract import canonical, catalog, digest, require

IO = ("--io", "--no-solver")
MIN, MAX = -(2**63), 2**63-1
TRAP = "kern: task failed (I/O, range or overflow)\n"
GAPS = {
    "aliasing": "No general references or mutable borrow permissions.",
    "shifts": "Safe integer shifts are absent.",
    "pattern_exhaustiveness": "No variant matching or exhaustiveness checker.",
    "foreign_layout": "No user-defined foreign data layout or FFI type rules.",
    "axioms": "No user axiom or transitive assumption manifest interface.",
    "cache_invalidation": "No proof cache with dependency invalidation to exercise.",
    "concurrency": "No safe concurrent tasks with synchronization or joins.",
    "secret_logging": "No secret value category with a formatting policy.",
    "nondeterminism": "No controlled nondeterministic effect or replay interface for contrasting cases.",
}


@dataclass(frozen=True)
class Execution:
    arguments: tuple = ()
    stdin: str = ""
    stdout: str = ""
    stderr: str = ""
    status: int = 0
    interrupt: bool = False


@dataclass(frozen=True)
class Witness:
    source: str
    flags: tuple = ()
    runs: tuple = ()
    diagnostic: str | None = None
    erased: str | None = None


def number(value, *args):
    return Execution(tuple(map(str, args)), stdout=f"{value}\n")


def task(body, declarations="", status=""):
    return "task" + status + " { " + declarations + " proc main(){ " + body + " } }\n"


def literal(seed, key, width):
    # Public domain separator. Input generation is independent of any candidate.
    return [int.from_bytes(sha256(f"public:{seed}:{key}:{i}".encode()).digest()[:2], "big") - 32768
            for i in range(width)]


def paired(rule, source, runs, invalid, code, flags=(), bad_flags=None, erased=None):
    bad_flags = flags if bad_flags is None else bad_flags
    good = Witness(source, flags, tuple(runs), erased=erased)
    bad = Witness(invalid, bad_flags, diagnostic=code)
    return rule, good, bad


def runtime(rule, source, result, invalid):
    return (rule, Witness(source, IO, (result,)),
            Witness(invalid, IO, (Execution(status=2, stderr=TRAP),)))


def families():
    from . import arithmetic, bindings, logic, tasks
    supported = {}
    for group in (arithmetic, bindings, logic, tasks):
        supported.update(group.FAMILIES)
    cases = {c["name"]: c for c in catalog()["cases"].values() if c["suite_id"] == "BS-CONFORM"}
    require(set(cases) == set(supported) | set(GAPS) and not (set(supported) & set(GAPS)),
            "incomplete or overlapping public family inventory")
    return cases, supported


def fixtures(only=None):
    cases, supported = families()
    require(only is None or only in supported, "no public controls for this selection")
    for family, case in cases.items():
        if family not in supported or (only and family != only):
            continue
        p = case["parameters"]
        seen, totals = set(), Counter()
        for i, (rule, positive, negative) in enumerate(supported[family](p["seed"]), 1):
            for side, witness in (("positive", positive), ("negative", negative)):
                require(bool(witness.runs) != bool(witness.diagnostic), "ambiguous oracle phase")
                require(side == "negative" or witness.runs, "non-executable positive")
                signature = (witness.source, witness.flags, tuple(x.interrupt for x in witness.runs))
                require(signature not in seen, f"duplicate stimulus in {family} {rule}")
                seen.add(signature)
                totals[side] += 1
                body = dict(rule=rule, polarity=side, case=case["id"], family=family,
                            template_sha256=digest(canonical(case)), seed=p["seed"],
                            source_sha256=digest(witness.source.encode()), **asdict(witness))
                yield dict(id=f"{case['id']}-public-{i:02d}-{side}", status="NOT_RUN",
                           purpose="public-development", scored=False, fixture_sha256=digest(canonical(body)),
                           recipe=body)
        for side in ("positive", "negative"):
            require(totals[side] >= p[f"minimum_{side}_instances"], "too few public controls")
