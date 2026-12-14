"""Nearest ranks and fixed-case analysis of paired observations."""

import math
import random

from . import contract, name, positive, require, unique

DRAWS = 10_000
SEED = 20261212
LATENCY_MS = {"M1-NOOP": 100, "M1-EDIT": 500, "M1-CLEAN": 5000, "M1-START": 25}


def rank(ordered, numerator, denominator=100):
    """Nearest rank without floating point rounding of the index."""
    require(ordered and 0 < numerator <= denominator, "invalid quantile")
    return ordered[(len(ordered) * numerator - 1) // denominator]


def distribution(values):
    ordered = sorted(positive(v) for v in values)
    n = len(ordered)
    require(n >= 30, "at least 30 independent observations required")
    return dict(n=n, mean=math.fsum(ordered) / n, median=rank(ordered, 50),
                p95=rank(ordered, 95) if n >= 100 else None,
                p99=rank(ordered, 99) if n >= 10_000 else None, worst=ordered[-1])


def paired_logs(records):
    # Never discard a failed oracle or silently omit an unmatched observation.
    blocks = unique(records, lambda b: name(b["block"]))
    require(len(blocks) >= 30, "at least 30 independent paired blocks required")
    require({v["first"] for v in blocks.values()} == {"candidate", "baseline"},
            "record both randomized execution orders")
    for row in blocks.values():
        require(row["candidate_ok"] is True and row["baseline_ok"] is True,
                "timing without passing oracles")
    candidate = [b["candidate"] for b in blocks.values()]
    baseline = [b["baseline"] for b in blocks.values()]
    summary = dict(candidate=distribution(candidate), baseline=distribution(baseline))
    logs = [math.log(positive(a / b)) for a, b in zip(candidate, baseline)]
    return logs, summary


def bounds(estimate, draws, family_size):
    ordered = sorted(draws)
    # Two-sided simultaneous family, including the equal-weight aggregate.
    # A tail below one empirical draw has no supported percentile estimate.
    denom = 40 * family_size
    simultaneous = None
    if denom <= len(ordered):
        simultaneous = [math.exp(rank(ordered, q, denom)) for q in (1, denom - 1)]
    return dict(ratio=math.exp(estimate),
                pointwise95=[math.exp(rank(ordered, q, 40)) for q in (1, 39)],
                simultaneous95=simultaneous)


def ratios(cells, expected, core, *, draws=DRAWS):
    require(set(cells) == set(expected) and len(expected) == len(set(expected)) > 0,
            "incomplete or repeated comparison family")
    rng = random.Random(SEED)
    result = {}
    case_draws = []
    estimates = []
    family_size = len(expected) + int(core)
    for case in sorted(expected):
        logs, summary = paired_logs(cells[case])
        n = len(logs)
        point = math.fsum(logs) / n
        samples = [math.fsum(rng.choices(logs, k=n)) / n for _ in range(draws)]
        result[case] = dict(**summary, **bounds(point, samples, family_size))
        if core:
            estimates.append(point)
            case_draws.append(samples)
    output = dict(cells=result, draws=draws, seed=SEED, family_size=family_size,
                  correction="two-sided percentile bootstrap with Bonferroni tails",
                  direction="candidate / baseline")
    if core:
        require(len(expected) == 47, "all 47 core cases required")
        aggregate = [math.fsum(draw) / 47 for draw in zip(*case_draws)]
        output["aggregate"] = bounds(math.fsum(estimates) / 47, aggregate, family_size)
    return output


def latency(cells, selector, templates, target):
    require(set(cells) == set(selector["case_ids"]), "incomplete latency cases")
    result = {}
    for case, records in cells.items():
        profile = templates[case]["parameters"]["optimization_profile"]
        require(len(records) >= 100, "p95 requires 100 observations per case")
        unique(records, lambda row: name(row["run_id"]))
        for row in records:
            require(row["oracle_ok"] is True and row["profile"] == profile,
                    "wrong profile or missing oracle")
        result[case] = dict(profile=profile, **distribution(r["wall_ms"] for r in records))
    return dict(limit_ms=LATENCY_MS[target], cases=result)


def analyze(plan, cells, directory):
    target = plan["target"]
    if target == "paired":
        require(isinstance(plan["cells"], list), "invalid comparison family")
        return ratios(cells, [name(x) for x in plan["cells"]], False)
    targets = contract(directory, "requirements.json")["targets"]
    selector = next(t["selector"] for t in targets if t["id"] == target)
    require(plan["machine"] == selector["reference_machine"] and
            plan["platform"] == selector["target"], "wrong machine or platform")
    if target == "M1-RUN":
        require(plan["profile"] == "optimized" and plan["baseline"] == "Rust" and
                plan["baseline_profile"] == "optimized", "require optimized Rust comparison")
        return ratios(cells, selector["case_ids"], True)
    suite = contract(directory, "benchmark_suites.json")
    return latency(cells, selector, {c["id"]: c for c in suite["cases"]}, target)
