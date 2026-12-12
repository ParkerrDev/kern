"""Plan or exercise public, synthetic campaign controls without scoring Kern."""
import argparse
from pathlib import Path
import sys

from extremes import extreme_spec, run_extremes
from observe import CATALOG_HASH, PROFILE_HASH, Collector, digest, encode, profiles
from records import artifact_spec, record_spec, run_artifacts, run_records
from storage import crash_spec, recovery_spec, run_crashes, run_recovery
from workflows import workflow_spec, run_workflow


HANDLERS = {
    "FLT-001": (record_spec, run_records),
    "FLT-002": (record_spec, run_records),
    "FLT-003": (workflow_spec, run_workflow),
    "FLT-004": (workflow_spec, run_workflow),
    "FLT-005": (crash_spec, run_crashes),
    "FLT-006": (recovery_spec, run_recovery),
    "FLT-007": (artifact_spec, run_artifacts),
    "FLT-010": (extreme_spec, run_extremes),
}


def plans(wanted=None):
    registry = profiles()
    if {k for k, row in registry.items() if row["mandatory_for_m1"]} != set(HANDLERS):
        raise ValueError("profile coverage changed")
    sources = {name: digest(Path(__file__).with_name(name).read_bytes())
               for name in ("campaign.py", "extremes.py", "observe.py", "records.py",
                            "storage.py", "workflows.py")}
    items = []
    for identifier, (builder, _) in HANDLERS.items():
        if wanted and identifier not in wanted:
            continue
        definition = registry[identifier]
        item = builder(definition)
        for name in ("locations", "kind", "multiplicity", "timing", "persistence", "trusted_components"):
            item[name] = definition[name]
        items.append(item)
    if not items:
        raise ValueError("empty control inventory")
    return dict(record="public-plan", profile_sha256=PROFILE_HASH, catalog_sha256=CATALOG_HASH,
                sources=sources, version="control-v1", status="NOT_RUN", frozen=False,
                research_only=["FLT-008", "FLT-009"], candidate_scored=False,
                trust=["control source", "Python runtime", "digest functions", "kernel", "CPU", "observer"],
                profiles=items)


def emit(data):
    sys.stdout.buffer.write(encode(data) + b"\n")


def run(plan, trace=None):
    for item in plan["profiles"]:
        collector = Collector(item, trace)
        HANDLERS[item["profile_id"]][1](collector)
        row = collector.report()
        row["plan_sha256"] = digest(encode(plan))
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "control"])
    parser.add_argument("--profile", choices=sorted(HANDLERS), action="append")
    parser.add_argument("--trace", action="store_true", help="emit per-trial JSON lines")
    parser.add_argument("--expect-plan", help="require the expected plan SHA-256")
    args = parser.parse_args()
    plan = plans(args.profile)
    binding = digest(encode(plan))
    if args.expect_plan and binding != args.expect_plan:
        parser.error("public plan digest mismatch")
    emit({"sha256": binding, "plan": plan})
    sys.stdout.buffer.flush()
    if args.action == "control":
        clean = True
        for row in run(plan, emit if args.trace else None):
            emit(row)
            clean &= row["control_conforms"]
            clean &= all(s["within_interval"] for s in row["notes"].get("statistical_checks", {}).values())
        return int(not clean)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
