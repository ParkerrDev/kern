"""Public harness accounting. All results are development observations."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import resource
import time

PROFILE_HASH = "11568fa73feabba81d70c9db57e7cac075cc1b0ff2da6af1ca02aa25b361dd1c"
CATALOG_HASH = "e8f324491908e5604f7be278d5cb8bdc5b35e78f604a03ace7aa54b08ec25e0d"
OUTCOMES = ("CORRECT_OR_MASKED", "CORRECTED_OR_RECOVERED", "DETECTED_FAILURE",
            "SILENT_WRONG_SUCCESS", "UNCLASSIFIED_TIMEOUT", "HARNESS_FAILURE", "UNACTIVATED")
LIMIT_NS = 1_000_000_000


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def digest(data):
    return sha256(data).hexdigest()


def pinned(name, expected):
    data = (Path(__file__).resolve().parents[1] / "catalog" / name).read_bytes()
    if digest(data) != expected:
        raise ValueError(f"unrecognized {name}")
    return json.loads(data)


def profiles():
    document = pinned("fault_profiles.json", PROFILE_HASH)
    cases = pinned("benchmark_suites.json", CATALOG_HASH)["cases"]
    ids = {c["parameters"]["fault_profile_id"]: c["id"] for c in cases if c["suite_id"] == "BS-FAULT"}
    if tuple(document["common_outcome_enum"]) != OUTCOMES:
        raise ValueError("outcome vocabulary changed")
    return {p["id"]: dict(p, case_id=ids[p["id"]]) for p in document["profiles"]}


@dataclass(frozen=True)
class Observation:
    success: bool
    correct: bool
    detected: bool = False
    restored: bool = False
    contract: bool = True
    activated: bool = True
    failed: bool = False
    timeout: bool = False


def classify(o):
    if o.failed:
        return "HARNESS_FAILURE"
    if o.timeout:
        return "UNCLASSIFIED_TIMEOUT"
    if not o.activated:
        return "UNACTIVATED"
    if o.success:
        if not o.correct or not o.contract:
            return "SILENT_WRONG_SUCCESS"
        if o.restored:
            return "CORRECTED_OR_RECOVERED"
        return "CORRECT_OR_MASKED"
    return "DETECTED_FAILURE" if o.detected else "HARNESS_FAILURE"


def campaign_spec(profile, fixture, count, controls):
    if count < 1 or controls < 1:
        raise ValueError("empty public campaign")
    pid = profile["id"]
    spec = dict(profile_id=pid, case_id=profile["case_id"], status="NOT_RUN",
                template_sha256=digest(encode(profile)), profile_version=profile["profile_version"],
                fixture=fixture, fixture_digest=digest(encode(fixture)),
                planned_trials=count, healthy_controls=controls, per_trial_deadline_ns=LIMIT_NS,
                injection="input_only" if pid == "FLT-010" else "fault_injection",
                oracle_id="public-" + pid + "-v1")
    return spec


class Collector:
    def __init__(self, spec, writer=None):
        self.spec, self.writer = spec, writer
        self.activated = self.violations = self.attempts = self.healthy = 0
        self.controls = self.false_alarms = self.exact = self.missing_recovery = 0
        self.outcomes = Counter({name: 0 for name in OUTCOMES})
        self.classes = {}
        self.start = time.monotonic_ns()
        self.cpu = time.process_time_ns()
        self.healthy_ns = self.trial_ns = 0
        self.chain = sha256()
        self.notes = {}

    def trial(self, key, operation, *, healthy=False, require_recovery=False, group="default"):
        before = time.monotonic_ns()
        try:
            result, detail = operation()
            if not isinstance(result, Observation):
                raise TypeError("missing observation")
        except Exception as error:
            result = Observation(False, False, failed=True, activated=False)
            detail = {"exception": type(error).__name__, "message": str(error)}
        ns = time.monotonic_ns() - before
        if ns > self.spec["per_trial_deadline_ns"]:
            result = Observation(result.success, result.correct, result.detected, result.restored,
                                 result.contract, result.activated, result.failed, True)
        outcome = classify(result)
        if healthy:
            self.controls += 1
            self.healthy_ns += ns
            self.false_alarms += int(result.detected)
            self.healthy += int(outcome == "CORRECT_OR_MASKED" and not result.detected)
        else:
            self.attempts += 1
            self.activated += int(result.activated)
            self.outcomes[outcome] += 1
            self.trial_ns += ns
            self.classes.setdefault(group, Counter())[outcome] += 1
            self.violations += int(not result.contract)
            self.exact += int(require_recovery and outcome == "CORRECTED_OR_RECOVERED")
            self.missing_recovery += int(require_recovery and outcome != "CORRECTED_OR_RECOVERED")
        row = [self.spec["profile_id"], self.controls if healthy else self.attempts,
               healthy, key, outcome, result.activated, result.contract, detail]
        self.chain.update(encode(row) + b"\n")
        if self.writer:
            self.writer({"record": "observation", "trace": row, "elapsed_ns": ns})
        return outcome

    def report(self):
        expected = self.spec["planned_trials"]
        clean = (self.healthy == self.controls == self.spec["healthy_controls"] and
                 not self.false_alarms and not self.violations and not self.missing_recovery and
                 self.activated == self.attempts == expected == sum(self.outcomes.values()) and
                 not any(self.outcomes[name] for name in OUTCOMES[3:]))
        injected = self.spec["injection"] == "fault_injection"
        return dict(record="public-control", profile=self.spec["profile_id"],
                    status="NOT_RUN", candidate_scored=False, control_conforms=clean,
                    fixture_digest=self.spec["fixture_digest"], healthy_attempted=self.controls,
                    healthy_correct=self.healthy, false_alarms_on_nofault_controls=self.false_alarms,
                    exact_required_recoveries=self.exact, recovery_misses=self.missing_recovery,
                    attempted=self.attempts, activated=self.activated,
                    unactivated=self.attempts - self.activated,
                    attempted_injections=self.attempts if injected else 0,
                    activated_injections=self.activated if injected else 0,
                    unactivated_injections=self.attempts - self.activated if injected else 0,
                    input_variants=0 if injected else self.attempts,
                    hardware_faults=0, outcomes=self.outcomes, classes=self.classes,
                    contract_violations=self.violations, healthy_operation_ns=self.healthy_ns,
                    fault_or_input_operation_ns=self.trial_ns, notes=self.notes,
                    elapsed_ns=time.monotonic_ns() - self.start, cpu_time_ns=time.process_time_ns() - self.cpu,
                    cumulative_harness_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                    trace_sha256=self.chain.hexdigest())
