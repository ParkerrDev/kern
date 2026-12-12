"""Check v0.1.0 raw result rows. Validation never confers an acceptance verdict."""
import argparse
from collections import Counter
from datetime import datetime
import json
from math import isclose
from pathlib import Path
import re
import sys

from evidence import Contract, Store, check_hex, parse, require


def present(data, fields, label):
    for key in fields.split():
        value = data.get(key)
        require(value is not None and (not isinstance(value, str) or value.strip()),
                f"missing {label}.{key}")


def timestamp(value):
    require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)",
                         value), "use ISO 8601 timestamps with timezone and up to six decimals")
    if not value.endswith("Z"):
        require(int(value[-2:]) < 60 and int(value[-5:-3]) < 24, "invalid timezone offset")
    return datetime.fromisoformat(value)


def measurement(row, metric):
    m = row["measurement"]
    unit, value = m["unit"], m["value"]
    n, d = m["numerator"], m["denominator"]
    require(unit == metric["unit"], "wrong metric unit")
    if m["started_at"] is not None or m["ended_at"] is not None:
        present(m, "started_at ended_at", "measurement")
        require(timestamp(m["started_at"]) <= timestamp(m["ended_at"]), "reversed timestamps")

    is_rate = unit in {"ratio", "fraction"} or "_per_" in unit
    quotient = is_rate and metric["id"] not in {"MET-MEM-011", "MET-FLT-022"}
    if row["record_status"] != "MEASURED":
        require(quotient or d is None, "not a quotient")
        require(value is None and d in (None, 0), "unmeasured value or denominator")
        require((n is None) == (d is None), "incomplete unavailable ratio")
        if row["record_status"] != "NOT_RUN" or d == 0:
            present(m, "exclusion_reason", "measurement")
        return

    require(m["exclusion_reason"] is None, "cannot exclude a measured value")
    present(m, "instrument instrument_version calibration_digest raw_trace_digest", "measurement")
    if unit == "identifier":
        require(isinstance(value, str) and value.strip(), "missing negotiated suite")
    else:
        require(isinstance(value, (float, int)), "numeric metric must contain a number")
        if not is_rate and unit not in {"ms", "cpu_seconds", "joules", "statistic",
                                        "numeric_units", "ulps", "exponent", "currency_units"}:
            require(int(value) == value, "non-integral count")
        if unit not in {"statistic", "exponent"} and metric["id"] not in {
            "MET-MEM-011", "MET-SEC-017", "MET-FLT-019", "MET-FLT-020"
        }:
            require(value >= 0, "negative metric")
    require((n is None) == (d is None), "incomplete numerator/denominator pair")
    if quotient:
        require(d is not None and d > 0, "undefined quotient")
        require(isclose(value, n / d, rel_tol=1e-12, abs_tol=0), "incorrect quotient")
    else:
        require(d is None, "non-quotient must not supply a numerator or denominator")
    if unit == "fraction" and metric["id"] not in {"MET-BLD-055", "MET-NUM-003"}:
        require(0 <= value <= 1, "invalid proportion")
        if d is not None:
            require(0 <= n <= d, "invalid proportion counts")


def agent_fields(row, case):
    a = row.get("agent")
    require(a is not None, "missing agent data")
    present(a, "task_id model_id tokenizer_id sampling_settings_digest task_snapshot_digest "
            "input_tokens cached_input_tokens output_tokens reasoning_tokens_included_in_output "
            "tool_context_tokens tokens_accounting_note task_wall_ms attempts accepted "
            "independently_correct", "agent")
    require("reasoning_tokens" in a, "report unavailable reasoning as null with a note")
    require(a["cached_input_tokens"] <= a["input_tokens"], "cached inputs exceed total")
    require(a["tool_context_tokens"] <= a["input_tokens"], "tool context exceeds input")
    reasoning = a["reasoning_tokens"]
    if a["reasoning_tokens_included_in_output"]:
        require(reasoning is None or reasoning <= a["output_tokens"], "reasoning exceeds output")
    accepted = a["accepted"]
    cap = case["parameters"]
    if accepted:
        require(row["oracle"]["result"] in {"PASS", "FAIL"}, "missing independent adjudication")
        require(a["attempts"] > 0, "accepted without an attempt")
        if not a["reasoning_tokens_included_in_output"]:
            require(reasoning is not None, "unknown cost of separate reasoning")
        total = a["input_tokens"] + a["output_tokens"]
        if not a["reasoning_tokens_included_in_output"]:
            total += reasoning
        require(total <= cap.get("maximum_total_tokens", 50000), "accepted over token budget")
        require(a["task_wall_ms"] <= 1000 * cap.get("maximum_wall_seconds", 1800),
                "accepted over wall budget")
        if case["suite_id"] == "BS-AGENT":
            require(a["independently_correct"] == (row["oracle"]["result"] == "PASS"),
                    "agent adjudication mismatch")
    direct = {"MET-AGN-001": "input_tokens", "MET-AGN-002": "output_tokens",
              "MET-AGN-012": "task_wall_ms"}
    if row["metric_id"] in direct:
        require(row["measurement"]["value"] == a[direct[row["metric_id"]]],
                "agent count mismatch")
    if row["metric_id"] == "MET-AGN-011" and accepted:
        require(row["measurement"]["value"] <= cap.get("maximum_compile_verify_invocations", 50),
                "accepted over invocation budget")


def fault_fields(row, case, contract):
    f = row.get("fault")
    require(f is not None, "missing fault data")
    present(f, "profile_id fixture_id event_index location kind multiplicity persistence "
            "activated outcome trusted_components_digest", "fault")
    require("detection_ms" in f and "recovery_ms" in f, "missing fault timing fields")
    require(f["profile_id"] == case["parameters"]["fault_profile_id"], "wrong fault profile")
    profile = contract.profiles[f["profile_id"]]
    bits = profile["multiplicity"].get("flipped_bits_per_trial")
    if bits is not None:
        require(bits == f["multiplicity"], "incorrect flipped bit count")
    outcome = f["outcome"]
    if row["record_status"] == "HARNESS_FAILURE":
        require(outcome == "HARNESS_FAILURE", "mismatched harness outcome")
        return
    require(outcome != "HARNESS_FAILURE", "harness failure cannot be MEASURED")
    require(f["activated"] == (outcome != "UNACTIVATED"), "activation mismatch")
    if outcome in {"SILENT_WRONG_SUCCESS", "UNCLASSIFIED_TIMEOUT", "UNACTIVATED"}:
        require(row["oracle"]["result"] != "PASS", "failed fault reported as passing")
    if outcome == "SILENT_WRONG_SUCCESS":
        require(row["oracle"]["result"] == "FAIL", "silent corruption requires failure")
    if row["metric_id"] in {"MET-FLT-014", "MET-FLT-015"}:
        field = "detection_ms" if row["metric_id"] == "MET-FLT-014" else "recovery_ms"
        require(f[field] == row["measurement"]["value"], "fault timing mismatch")


def assurance(row, suite):
    candidate, oracle = row["candidate"], row["oracle"]
    profile = candidate["assurance_profile"]
    require(profile not in {"HARDENED", "PQ_PROFILE"}, "use additive policy in additional_profiles")
    if row["record_status"] != "MEASURED":
        statuses = {"NOT_RUN": {"NOT_RUN"}, "BLOCKED": {"NOT_RUN", "UNRESOLVED"},
                    "HARNESS_FAILURE": {"FAIL", "NOT_RUN", "UNRESOLVED"},
                    "NOT_APPLICABLE": {"NOT_APPLICABLE"}}
        require(oracle["result"] in statuses[row["record_status"]], "incompatible oracle status")
        return
    require(oracle["result"] in {"PASS", "FAIL", "UNRESOLVED"}, "unmeasured oracle")
    if oracle["result"] == "PASS":
        require(oracle["evidence_kind"] != "ASSUMPTION", "assumption used as a pass")
        require(oracle["unresolved_obligations"] == 0, "unresolved passing obligations")
        if suite == "BS-ASM" and oracle["evidence_kind"] == "PROOF":
            require(profile in {"MACHINE_VERIFIED", "BASELINE_DECLARED"},
                    "CPU proof must identify the machine assurance layer")
        if suite == "BS-PROOF":
            require(oracle["evidence_kind"] == "PROOF", "test substituted for proof")
        if row["metric_id"] in {"MET-PRF-003", "MET-PRF-004"}:
            require(row["measurement"]["value"] == 0, "unresolved or unapproved proof")
    if profile in {"SOURCE_VERIFIED", "MACHINE_VERIFIED"}:
        present(candidate, "checker_version source_digest approved_assumptions_digest", "candidate")
        require(candidate["approved_assumptions_digest"] == oracle["assumption_manifest_digest"],
                "proof assumptions do not match approved assumptions")
    if profile == "MACHINE_VERIFIED":
        require(candidate["artifact_kind"] in {"executable", "object"} and
                candidate["binary_digest"], "machine claim missing machine bytes")


def provenance(row, case):
    c, env, inputs = row["candidate"], row["environment"], row["inputs"]
    present(c, "revision compiler_version flags isa_features foreign_manifest_digest "
            "approved_assumptions_digest", "candidate")
    if c["artifact_kind"] == "executable":
        present(c, "linker_version", "candidate")
    present(env, "hardware_manifest_digest kernel_version cpu_model cpu_microcode storage_model "
            "filesystem governor affinity smt thermal_state power_policy locale timezone", "environment")
    present(inputs, "seed generator_revision dependency_lock_digest command_digest warmup "
            "input_bytes records arguments output_sink worker_count", "inputs")
    present(row["oracle"], "evidence_digest exit_code stdout_digest stderr_digest "
            "expected_output_digest unresolved_obligations assumption_manifest_digest", "oracle")
    present(row["provenance"], "runner_revision raw_log_digest", "provenance")
    params = case["parameters"]
    if "seed" in params:
        require(inputs["seed"] == params["seed"], "wrong seed")
    if "seeds" in params:
        require(inputs["seed"] in params["seeds"], "unregistered seed")
    if "input_bytes" in params:
        require(inputs["input_bytes"] == params["input_bytes"], "input length mismatch")
    if "optimization_profile" in params:
        require(c["optimization_profile"] == params["optimization_profile"], "wrong build profile")
    if case["suite_id"] == "BS-HTTP":
        present(env, "network_fixture_digest", "environment")
    if case["suite_id"] == "BS-ASM":
        require(c["target"] == params["target"], "wrong assembly target")


def validate(row, contract, store):
    error = next(contract.validator.iter_errors(row), None)
    if error is not None:
        raise ValueError(f"{error.json_path}: {error.message}")
    case = contract.cases.get(row["case_id"])
    metric = contract.metrics.get(row["metric_id"])
    require(case and metric, "unknown case or metric")
    suite = case["suite_id"]
    require(metric["category"] in contract.categories[suite], "metric outside suite")
    for section in [row, *(v for v in row.values() if isinstance(v, dict))]:
        for key, value in section.items():
            if key.endswith("_digest") and value is not None:
                check_hex(value)
            if isinstance(value, str) and key != "notes":
                require(value.strip(), f"blank field {key}")
    measurement(row, metric)
    if row["record_status"] == "MEASURED":
        provenance(row, case)
        if suite in {"BS-AGENT", "BS-ATTACK"} or metric["category"] == "AGN":
            agent_fields(row, case)
        else:
            require(row.get("agent") is None, "unexpected agent section")
        if suite == "BS-FAULT":
            fault_fields(row, case, contract)
        else:
            require(row.get("fault") is None, "unexpected fault section")
    assurance(row, suite)
    if row["record_status"] in {"MEASURED", "HARNESS_FAILURE"}:
        require(store is not None, "supply the evaluator's plan and evidence store")
        if row["record_status"] == "HARNESS_FAILURE":
            present(row["provenance"], "raw_log_digest", "provenance")
            if suite == "BS-FAULT":
                fault_fields(row, case, contract)
        store.bind(row)


def read_rows(path, contract, store):
    counts, seen, found = Counter(), set(), set()
    with path.open("rb") as stream:
        for index, line in enumerate(stream, 1):
            try:
                row = parse(line)
                validate(row, contract, store)
                key = (row["run_id"], row["case_id"], row["metric_id"],
                       row["inputs"]["sample_index"])
                require(key not in seen, "duplicate raw sample")
                seen.add(key)
                if row["record_status"] in {"MEASURED", "HARNESS_FAILURE"}:
                    found.add(row["oracle"]["evidence_digest"])
                counts[row["record_status"]] += 1
            except (ValueError, OSError, RecursionError, OverflowError) as error:
                raise ValueError(f"line {index}: {error}") from error
    require(seen, "empty record file")
    if store is not None:
        require(found == store.receipts, "incomplete evaluator receipt batch")
    return dict(record_status=counts, scored=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path, help="extracted language_goal_v0_1")
    parser.add_argument("rows", type=Path, help="one UTF-8 JSON object per line")
    parser.add_argument("--evidence", type=Path, help="external directory of SHA-256 blobs")
    parser.add_argument("--plan-sha256", help="independently pinned evaluator plan")
    parser.add_argument("--receipts-sha256", help="independent post-run receipt index")
    args = parser.parse_args()
    try:
        contract = Contract(args.contract)
        pins = (args.evidence, args.plan_sha256, args.receipts_sha256)
        require(all(pins) or all(v is None for v in pins), "supply all three evidence options")
        store = Store(*pins, contract) if args.evidence else None
        print(json.dumps(read_rows(args.rows, contract, store), sort_keys=True))
    except (ValueError, OSError, RecursionError, OverflowError) as error:
        print(f"invalid records: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
