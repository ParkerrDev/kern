"""Unscored Blood comparison inventory for the public v0.1.0 contract.

The axes describe a review space, never a count of comparable observations.
Use summary() for dashboards and plan() for the lossless catalog links. The
only optional inputs to project() are gap notices. It cannot admit results,
change policy, mark a cell inapplicable, or issue a favorable verdict.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

from evaluation.contract import MANIFEST_SHA, PUBLIC, canonical, catalog, digest, manifest, require


REVISION = "16bcbeefbb553d971d6462f554e00de412a9af95"
REPOSITORY = "https://github.com/anomalyco/blood"
SCHEMA = "kern.blood.matrix.v1"

TRACKS = {
    "idiomatic": "Independently reviewed ordinary defaults. Disclose each guarantee and cost.",
    "equal_assurance": "Match required guarantees, trusted boundaries and complete verification costs.",
}
HARDWARE = {
    "H1": "Dedicated x86_64-linux-gnu workstation. H1 absolute gates only.",
    "H2": "Native aarch64-linux-gnu. Report separately from H1.",
    "H3": "Pinned physical GPU and host. Native code, drivers and complete host/device costs.",
}
ISA = {"x86_64-linux-gnu": "H1", "aarch64-linux-gnu": "H2"}
GAPS = {
    "unavailable": "BLOCKED", "unsupported": "BLOCKED", "missing": "NOT_RUN",
    "incorrect": "FAIL", "failed_gate": "FAIL", "unresolved_obligations": "INCONCLUSIVE",
    "mismatched": "INCONCLUSIVE", "noncomparable": "INCONCLUSIVE", "tie": "INCONCLUSIVE",
    "insufficient": "INCONCLUSIVE", "undefined_denominator": "INCONCLUSIVE",
    "unreviewed": "INCONCLUSIVE", "instrumentation": "BLOCKED",
}
# These are review entry points only. The exact target selectors and named
# comparators remain in the original target rows. No route grants eligibility.
ANCHORS = {
    "M1-CONFORM": "BS-CONFORM", "M1-VERIFY": "BS-PROOF", "M1-TOOLS": "BS-GREP BS-LS BS-FIND BS-HTTP",
    "M1-AGENT": "BS-AGENT", "M1-ATTACK": "BS-ATTACK", "M1-FAULT": "BS-FAULT",
    "M1-FUZZ": "BS-FUZZ", "M1-REPRO": "BS-TOOL", "M1-PQ": "BS-PQ",
    "M1-ASM": "BS-ASM", "M1-GPU": "BS-GPU",
    "X-COMP100-WARM": "BS-BUILD", "X-COMP100-COLD": "BS-BUILD",
    "X-TOKENS": "BS-AGENT BS-ATTACK BS-PROOF", "X-PROOF": "BS-PROOF BS-BUILD",
    "X-RESILIENCE": "BS-FAULT", "X-C-COMPILE": "BS-BUILD", "X-STRICTNESS": "BS-CONFORM",
}
ALL_SUITES = {"X-DOMINANCE", "X-C-RUNTIME", "X-MEMORY"}


def rule(metric):
    role = metric["role"]
    if role.startswith("optimize_"):
        return {"minimize": "upper95_strictly_below_parity",
                "maximize": "lower95_strictly_above_parity",
                "observe": "direction_unresolved"}[metric["direction"]]
    if role in {"hard_gate", "hard_gate_or_coverage_accounting"}:
        return "gate_or_coverage_only"
    require(role == "diagnostic", "unknown metric role")
    return "diagnostic_only"


def denominator(key, unit):
    if key in {"MET-MEM-011", "MET-FLT-022"}:
        return "derived_from_trace"
    if unit in {"fraction", "ratio"} or "_per_" in unit:
        return "positive_underlying_denominator"
    return "not_a_quotient"


def hardware_links(case):
    # Preserve target constraints on the templates. A route is a starting
    # point for review and does not remove other hardware coordinates.
    p = case["parameters"]
    if case["suite_id"] == "BS-GPU":
        require(p["target"] == "physical H3 frozen in M0", "unexpected GPU target")
        return ("H3",)
    if "reference_machine" in p:
        require(p["reference_machine"] == "H1", "unexpected reference host")
        return ("H1",)
    if "targets" in p:
        return tuple(ISA[x] for x in p["targets"])
    if "target" in p and case["suite_id"] != "BS-FUZZ":
        return (ISA[p["target"]],)
    return ("H1", "H2")


def objectives(groups):
    """Link every target to the additional review without replacing any gate."""
    template_targets = defaultdict(list)
    objectives = {}
    for key, target in groups["targets"].items():
        selector = target.get("selector")
        if selector is not None:
            ids = selector["case_ids"]
            require(len(set(ids)) == len(ids) == selector["expected_case_count"], key)
            require(set(selector["metric_ids"]) <= groups["metrics"].keys(), key)
            for tid in ids:
                template_targets[tid].append(key)
            suites = sorted({groups["cases"][tid]["suite_id"] for tid in ids})
            source = "catalog_selector"
        else:
            suites = sorted(groups["suites"]) if key in ALL_SUITES else ANCHORS[key].split()
            source = "review_anchor"
        require(suites and set(suites) <= groups["suites"].keys(), key)
        objectives[key] = dict(anchor=source, suites=suites, tracks=list(TRACKS),
                               comparator="Blood", status="BLOCKED")
    return objectives, template_targets


def routes(groups, selectors):
    # Factor by identical catalog constraints. The product is expanded on
    # lookup only. Preserve selectors like M1-START even outside the suite's
    # metric_categories, and retain every off-route coordinate for review.
    grouped = defaultdict(list)
    for key, case in groups["cases"].items():
        grouped[(case["suite_id"], case["scope"], case["core_performance_case"],
                 hardware_links(case), tuple(selectors[key]))].append(key)
    rows = []
    for (sid, scope, core, machines, keys), templates in grouped.items():
        categories = groups["suites"][sid]["metric_categories"]
        extras = {mid for key in keys for mid in groups["targets"][key]["selector"]["metric_ids"]
                  if groups["metrics"][mid]["category"] not in categories}
        rows.append(dict(suite=sid, scope=scope, core=core, hardware_links=list(machines),
                         selectors=list(keys), extra_metric_links=sorted(extras), templates=templates))
    return rows


def _counts(axes):
    metrics, groups = axes["metrics"], axes["template_groups"]
    optimizations = [m for m in metrics.values() if m["role"].startswith("optimize_")]
    directions = Counter(m["direction"] for m in optimizations)
    scopes = Counter()
    for row in groups:
        scopes[row["scope"]] += len(row["templates"])
    dimensions = len(axes["tracks"]) * len(axes["hardware"])
    all_templates = sum(scopes.values())
    review = dimensions * all_templates
    return dict(suites=len(axes["suites"]), templates=all_templates, scopes=dict(scopes),
                core_templates=sum(len(r["templates"]) for r in groups if r["core"]),
                metrics=len(metrics), directions=dict(Counter(m["direction"] for m in metrics.values())),
                roles=dict(Counter(m["role"] for m in metrics.values())),
                optimization_roles=len(optimizations), optimization_directions=dict(directions),
                directional_optimization_metrics=directions["minimize"] + directions["maximize"],
                milestones=dict(Counter(t["milestone"] for t in axes["targets"].values())),
                tracks=list(axes["tracks"]), hardware=list(axes["hardware"]),
                review_coordinates=review * len(metrics),
                optimization_role_coordinates=review * len(optimizations),
                directional_optimization_coordinates=review * (directions["minimize"] + directions["maximize"]))


def plan():
    groups = catalog()
    files = manifest((PUBLIC / "package_manifest.json").read_bytes())
    original = groups["comparators"]["Blood"]
    require(original["applicable_cells"] is None, "review supplied applicability")
    parallels, selectors = objectives(groups)
    metrics = {key: dict(category=m["category"], role=m["role"], direction=m["direction"],
                         unit=m["unit"], denominator=denominator(key, m["unit"]), rule=rule(m))
               for key, m in groups["metrics"].items()}
    axes = dict(metrics=metrics, tracks=dict(TRACKS), hardware=dict(HARDWARE),
                suites={sid: row["metric_categories"] for sid, row in groups["suites"].items()},
                template_groups=routes(groups, selectors), targets=groups["targets"],
                blood_review=parallels)
    policy = dict(
        product=["template", "metric", "track", "hardware"],
        links="Suite categories, exact target selectors and hardware links guide review only. "
              "Keep every product coordinate until independent applicability adjudication.",
        catalog="Resolve all IDs, case parameters, scopes, metric definitions, aggregation and obligations "
                "in the pinned catalog. Preserve each original target, baseline and predicate verbatim.",
        overlay="For each target, compare Blood on every applicable optimization endpoint in both tracks. "
                "No numeric threshold is transferred from a named comparator. Gates remain gates.",
        matches=["correct outputs on both arms", "unchanged hard gates and assurance profile requirements",
                 "identical work, input, output, sink, endpoint, host and cache state",
                 "separate build profiles and dependency closures", "same theorem, library and axiom scope",
                 "same algorithm, numerical semantics, security, fault model and availability constraints",
                 "matched agent budgets, models, seeds, tokenizers and completion constraint",
                 "native per-target evidence", "independent artifacts, adjudication and reproduction"],
        statistics=dict(confidence=0.95, paired_blocks_minimum=30, p95_observations=100,
                        p99_operations=10000, quantiles="nearest_rank", bootstrap_resamples=10000,
                        bootstrap_seed=20261212, randomize_order=True, retain_valid_slow_runs=True,
                        agent_unit="task clusters within model strata",
                        every_cell="Preregister the entire family, simultaneous confidence method and "
                                   "interim policy before measurement. Strict favorable bound in every cell.",
                        simultaneous_procedure=None, family_digest=None),
        denominators="Require positive denominators for quotients and complete matched support. "
                     "A missing instrument, undefined rate or unreviewed direction supplies no comparison.",
        agents=dict(assigned="N", accepted="A", incorrect_accepted="W", correct_accepted="C",
                    rates=["W/A", "W/N", "C/N", "A/N"], tokens=["total/N", "complete program", "total/C"],
                    metric_ids=["MET-AGN-003", "MET-AGN-025", "MET-AGN-026", "MET-AGN-027"],
                    accounting="Retain all agents, failed attempts, proofs and configuration. "
                               "Report source-only and dependency closure separately. Zero baseline "
                               "errors cannot establish the risk ratio."),
        exclusions="No automatic exclusions or inferred comparability. Preserve unsupported, blocked, "
                   "incorrect, tied and mismatched rows. No aggregate can replace an outstanding cell.",
        raw_evidence="Evaluation uses the authenticated result_record.schema.json and separate custody. "
                     "No gap notice or development measurement is qualifying evidence.",
    )
    return dict(schema=SCHEMA, status="BLOCKED", frozen=False, scored=False,
                contract=dict(manifest_sha256=MANIFEST_SHA, version="0.1.0",
                              file_sha256={k: v["sha256"] for k, v in files.items()}),
                blood=dict(repository=REPOSITORY, revision=REVISION, catalog=original,
                           compiler_version=None, compiler_sha256=None,
                           compiler_status="BLOCKED", reference="docs/references.md",
                           reason="No public compiler at this revision. Existing tools do not establish "
                                  "compiler cost or complete language coverage.",
                           follow_up="Obtain and pin the compiler and dependencies, then have an independent "
                                     "reviewer freeze equivalent workloads and applicable cells."),
                counts=_counts(axes), axes=axes, policy=policy)



def _plan_bytes(document):
    return canonical(document) + b"\n"


def _lookup(axes, template, metric, track, hardware):
    require(metric in axes["metrics"] and track in axes["tracks"] and hardware in axes["hardware"],
            "unknown metric, track or hardware")
    group = next((r for r in axes["template_groups"] if template in r["templates"]), None)
    require(group is not None, "unknown template")
    definition = axes["metrics"][metric]
    links = []
    if definition["category"] in axes["suites"][group["suite"]]:
        links.append("suite_category")
    for tid in group["selectors"]:
        selector = axes["targets"][tid]["selector"]
        if metric in selector["metric_ids"] and selector.get("reference_machine", hardware) == hardware:
            links.append(tid)
    return dict(template=template, suite=group["suite"], scope=group["scope"], core=group["core"],
                metric=metric, definition=definition, track=track, hardware=hardware,
                template_hardware_link=hardware in group["hardware_links"], metric_links=links,
                review="NOT_RUN", applicable=None, comparable=None, scored=False)


def cell(template, metric, track, hardware):
    """Resolve one potential coordinate without declaring it applicable."""
    return _lookup(plan()["axes"], template, metric, track, hardware)


def project(records=()):
    """Inventory gap notices only. Input is deliberately not a score format.

    Each notice identifies one (template, metric, track, hardware), the exact
    plan_sha256 and blood_revision, an issue from GAPS, reason and evidence_sha256.
    Evidence hashes are untrusted references. A notice never clears a gap.
    Retain the original notice file separately for inspection.
    """
    p = plan()
    axes, counts = p["axes"], p["counts"]
    pin = digest(_plan_bytes(p))
    issues = Counter()
    unique = set()
    coordinates = set()
    directional = set()
    rows = []
    fields = {"template", "metric", "track", "hardware", "issue", "reason", "evidence_sha256",
              "plan_sha256", "blood_revision"}
    for row in records:
        require(type(row) is dict and row.keys() == fields, "expected gap notice fields only")
        require(all(type(x) is str and x.strip() for x in row.values()), "missing gap detail")
        require(row["plan_sha256"] == pin and row["blood_revision"] == REVISION, "stale matrix or revision")
        require(re.fullmatch("[0-9a-f]{64}", row["evidence_sha256"]), "expected evidence SHA-256")
        coord = tuple(row[k] for k in ("template", "metric", "track", "hardware"))
        entry = _lookup(axes, *coord)
        issue = row["issue"]
        require(issue in GAPS, "only unresolved gaps are representable")
        key = (*coord, issue, row["evidence_sha256"])
        require(key not in unique, "duplicate gap evidence")
        unique.add(key)
        issues[issue] += 1
        coordinates.add(coord)
        rows.append(dict(**row, reported_state=GAPS[issue]))
        m = entry["definition"]
        if m["role"].startswith("optimize_") and m["direction"] in {"minimize", "maximize"}:
            directional.add(coord)
    return dict(schema=SCHEMA, status=p["status"], scored=False, frozen=False,
                repository=REPOSITORY, revision=REVISION, compiler=p["blood"]["compiler_status"],
                plan_sha256=pin, counts=counts,
                direction_unresolved=[k for k, v in axes["metrics"].items()
                                      if v["rule"] == "direction_unresolved"],
                review=dict(notices=len(rows), coordinates_with_notices=len(coordinates),
                            coordinates_without_notices=counts["review_coordinates"] - len(coordinates),
                            directional_without_notices=counts["directional_optimization_coordinates"]
                            - len(directional), issues=dict(issues), authorized_exclusions=0),
                acceptance=dict(applicable=None, comparable=None, verified_pairs=0,
                                hard_gates_satisfied=None, simultaneous_bounds=None,
                                strict_wins=None, fraction_won=None, dominance_established=False),
                blockers=["compiler_unavailable", "independent_freeze_pending", "host_pins_pending",
                          "applicability_unresolved", "simultaneous_family_unregistered",
                          "direction_unresolved"],
                gap_notices=rows)


def summary():
    return project()


def unique_fields(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate notice field")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan", help="print the factored catalog plan as canonical JSON")
    commands.add_parser("summary", help="print the unscored dashboard projection")
    commands.add_parser("check", help="match an exact plan file").add_argument("path", type=Path)
    commands.add_parser("project", help="inspect a JSON list of gap notices").add_argument("path", type=Path)
    lookup = commands.add_parser("cell", help="inspect one review coordinate")
    for field in ("template", "metric", "track", "hardware"):
        lookup.add_argument(field)
    args = parser.parse_args()
    try:
        if args.command == "plan":
            result = plan()
        elif args.command == "cell":
            result = cell(args.template, args.metric, args.track, args.hardware)
        elif args.command == "project":
            notices = json.loads(args.path.read_bytes(), object_pairs_hook=unique_fields)
            require(type(notices) is list, "expected notice array")
            result = project(notices)
        else:
            if args.command == "check":
                require(args.path.read_bytes() == _plan_bytes(plan()), "plan differs from locked inventory")
            result = summary()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(_plan_bytes(result))


if __name__ == "__main__":
    main()
