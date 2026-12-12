"""Synthetic rows, generated only inside isolated test directories. No scores."""
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from evidence import MANIFEST, Contract, Store, canonical, claim_digest, digest, parse, policy
from validate import read_rows, validate


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract = Contract(cls.root)

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.directory = Path(work.name)
        self.rows = self.directory / "test.jsonl"
        self.blob = self.save(b"synthetic attachment")
        h = self.blob
        self.row = dict(
            schema_version="0.1.0", run_id="synthetic", case_id="BS-GREP-0001",
            metric_id="MET-RUN-001", record_status="MEASURED",
            candidate=dict(language="test", revision="test", source_digest=h,
                           source_availability="available", binary_digest=h,
                           artifact_kind="executable", compiler="test", target="x86_64-linux-gnu",
                           compiler_version="test", linker_version="test", checker_version="test",
                           optimization_profile="fast", assurance_profile="SAFE_NATIVE",
                           foreign_manifest_digest=h, approved_assumptions_digest=h,
                           flags=[], isa_features=[]),
            environment=dict(machine_id="test", hardware_manifest_digest=h, os="test",
                             core_count=1, ram_bytes=1, kernel_version="test", cpu_model="test",
                             cpu_microcode="test", storage_model="test", filesystem="test",
                             governor="test", affinity="test", smt="test", thermal_state="test",
                             power_policy="test", locale="C", timezone="UTC", page_cache_state="warm",
                             compiler_cache_state="cold", proof_cache_state="cold",
                             dependency_cache_state="cold", daemon_state="none"),
            inputs=dict(suite_manifest_digest=None, specification_digest=h, fixture_digest=h,
                        oracle_digest=h, seed=2001, sample_index=0, generator_revision="test",
                        dependency_lock_digest=h, command_digest=h, warmup=False, input_bytes=0,
                        records=0, arguments=[], output_sink="drained fixed sink", worker_count=1),
            measurement=dict(value=2, unit="ms", numerator=None, denominator=None,
                             instrument="test", instrument_version="test", calibration_digest=h,
                             started_at="2026-01-01T00:00:00Z", ended_at="2026-01-01T00:00:00.002Z",
                             exclusion_reason=None, raw_trace_digest=h),
            oracle=dict(result="PASS", evidence_kind="SAMPLED_TEST", evidence_digest=None,
                        exit_code=0, stdout_digest=h, stderr_digest=h, expected_output_digest=h,
                        unresolved_obligations=0, assumption_manifest_digest=h),
            provenance=dict(runner_revision="test", protocol_version="0.1.0", evaluator="test",
                            notes="Synthetic test only.", raw_log_digest=h),
        )
        self.bind()

    def save(self, data):
        key = digest(data)
        (self.directory / key).write_bytes(data)
        return key

    def bind(self):
        cell = dict(policy=policy(self.row), requirements=["BEN-010"])
        self.pin = self.save(canonical(dict(contract_digest=MANIFEST, cells=[cell],
                                            dependencies=[self.blob])))
        self.row["inputs"]["suite_manifest_digest"] = self.pin
        self.sign_test_row()

    def sign_test_row(self):
        key = self.save(canonical(dict(claim_digest=claim_digest(self.row),
                                       dependencies=[self.blob])))
        self.row["oracle"]["evidence_digest"] = key
        self.index = self.save(canonical(dict(plan=self.pin, receipts=[key])))
        self.store = Store(self.directory, self.pin, self.index, self.contract)

    def reject(self, section, field, value, reason):
        with self.subTest(field=field, value=value):
            row = deepcopy(self.row)
            (row[section] if section else row)[field] = value
            with self.assertRaisesRegex(ValueError, reason):
                validate(row, self.contract, self.store)

    def test_digest_pin(self):
        root = self.directory / "package"
        shutil.copytree(self.root, root)
        (root / "metrics.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "contract file changed"):
            Contract(root)
        (root / "package_manifest.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "unknown contract manifest"):
            Contract(root)

    def test_strict_json(self):
        for malformed in [b'{"x":0,"x":1}', b'NaN', b'Infinity', b'1e5000', b'1e-5000']:
            with self.assertRaises(ValueError):
                parse(malformed)
        self.reject(None, "unrecognized", 0, "Additional properties")
        self.reject("measurement", "value", "0", "numeric metric")
        self.reject(None, "run_id", " ", "blank field")

    def test_catalog(self):
        self.reject(None, "case_id", "BS-ABC-0001", "unknown case")
        self.reject(None, "metric_id", "MET-RUN-999", "unknown case")
        self.reject(None, "metric_id", "MET-PRF-001", "outside suite")
        self.reject("measurement", "unit", "bytes", "wrong metric unit")
        self.reject("inputs", "seed", 1, "wrong seed")
        self.reject("inputs", "input_bytes", 1, "input length")

    def test_ratio(self):
        self.row["metric_id"] = "MET-COR-002"
        self.row["measurement"].update(value=0.5, unit="fraction", numerator=1, denominator=2)
        self.bind()
        validate(self.row, self.contract, self.store)
        self.reject("measurement", "denominator", 0, "undefined quotient")
        self.reject("measurement", "numerator", None, "incomplete numerator")
        self.reject("measurement", "numerator", 0, "incorrect quotient")
        self.row["measurement"].update(value=1.5, numerator=3)
        with self.assertRaisesRegex(ValueError, "invalid proportion"):
            validate(self.row, self.contract, self.store)

    def test_times(self):
        self.reject("measurement", "ended_at", "2026-01-01T01:00:00+02:00", "reversed")
        self.reject("measurement", "started_at", "2026-01-01T00:00:00", "timestamps")
        self.reject("measurement", "exclusion_reason", "slow", "cannot exclude")

    def test_unmeasured(self):
        self.row.update(record_status="BLOCKED")
        self.row["oracle"].update(result="NOT_RUN", evidence_digest=None)
        self.row["measurement"].update(value=None, exclusion_reason="instrument unavailable")
        validate(self.row, self.contract, None)
        self.reject("measurement", "value", 0, "not of type 'null'")
        self.reject("measurement", "exclusion_reason", " ", "blank field")
        self.reject("oracle", "result", "PASS", "incompatible oracle")

    def test_harness_failure(self):
        self.row.update(record_status="HARNESS_FAILURE")
        self.row["oracle"]["result"] = "UNRESOLVED"
        self.row["measurement"].update(value=None, exclusion_reason="lost instrument")
        self.bind()
        validate(self.row, self.contract, self.store)
        self.reject("measurement", "value", 0, "unmeasured")
        self.reject("oracle", "result", "PASS", "incompatible oracle")

    def test_assurance(self):
        self.reject("oracle", "unresolved_obligations", 1, "unresolved passing")
        self.reject("oracle", "evidence_kind", "ASSUMPTION", "assumption used")
        self.reject("candidate", "assurance_profile", "PQ_PROFILE", "additive")
        self.row["candidate"].update(assurance_profile="MACHINE_VERIFIED",
                                     additional_profiles=["HARDENED", "PQ_PROFILE"])
        self.bind()
        validate(self.row, self.contract, self.store)
        self.reject("candidate", "checker_version", None, "checker_version")
        self.reject("candidate", "artifact_kind", "source_only", "machine bytes")
        self.reject("oracle", "assumption_manifest_digest", "0" * 64, "approved assumptions")
        self.row.update(case_id="BS-PROOF-0001", metric_id="MET-PRF-012")
        self.row["measurement"]["unit"] = "bytes"
        self.reject("oracle", "evidence_kind", "STATIC_CHECK", "test substituted")

    def test_agents(self):
        self.row.update(case_id="BS-AGENT-0001", metric_id="MET-AGN-001")
        self.row["inputs"]["seed"] = 6101
        self.row["measurement"].update(value=20, unit="tokens")
        self.row["agent"] = dict(task_id="test", model_id="test", tokenizer_id="test",
                                 sampling_settings_digest=self.blob, input_tokens=20,
                                 output_tokens=200, reasoning_tokens=120, tool_context_tokens=15,
                                 cached_input_tokens=10, reasoning_tokens_included_in_output=True,
                                 tokens_accounting_note="Synthetic", task_wall_ms=2, attempts=1,
                                 accepted=True, independently_correct=True,
                                 task_snapshot_digest=self.blob)
        self.bind()
        validate(self.row, self.contract, self.store)
        self.reject(None, "agent", None, "missing agent")
        self.reject("agent", "output_tokens", 50000, "token budget")
        self.reject("agent", "task_wall_ms", 1800001, "wall budget")
        self.reject("agent", "cached_input_tokens", 22, "cached inputs")
        self.reject("agent", "reasoning_tokens", 201, "reasoning exceeds")
        self.reject("agent", "independently_correct", False, "adjudication")
        self.reject("measurement", "value", 30, "agent count")
        self.reject("oracle", "result", "UNRESOLVED", "adjudication")
        self.row["oracle"]["result"] = "FAIL"
        self.row["agent"]["independently_correct"] = False
        self.bind()
        validate(self.row, self.contract, self.store)

    def test_fault(self):
        self.row.update(case_id="BS-FAULT-0001", metric_id="MET-FLT-001")
        self.row["measurement"].update(value=1, unit="injections")
        self.row["fault"] = dict(profile_id="FLT-001", fixture_id="test", event_index=0,
                                 location="test", kind="test", multiplicity=1, persistence="test",
                                 activated=True, outcome="CORRECTED_OR_RECOVERED", detection_ms=1,
                                 recovery_ms=2, trusted_components_digest=self.blob)
        self.bind()
        validate(self.row, self.contract, self.store)
        self.reject(None, "fault", None, "missing fault")
        self.reject("fault", "profile_id", "FLT-002", "wrong fault profile")
        self.reject("fault", "multiplicity", 2, "flipped bit count")
        self.reject("fault", "activated", False, "activation mismatch")
        self.reject("fault", "outcome", "SILENT_WRONG_SUCCESS", "failed fault")
        self.reject("fault", "outcome", "HARNESS_FAILURE", "harness failure")

    def test_stale_evidence(self):
        with self.assertRaisesRegex(ValueError, "supply the evaluator"):
            validate(self.row, self.contract, None)
        self.reject("inputs", "oracle_digest", "0" * 64, "outside evaluator plan")
        self.reject("measurement", "value", 3, "stale evidence receipt")
        self.reject("oracle", "evidence_digest", self.blob, "unregistered receipt")
        self.reject("inputs", "suite_manifest_digest", self.blob, "wrong plan pin")
        (self.directory / self.blob).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed blob"):
            validate(self.row, self.contract, self.store)

    def test_cli(self):
        self.rows.write_bytes(canonical(self.row) + b"\n")
        cmd = [sys.executable, Path(__file__).with_name("validate.py"), self.root, self.rows,
               "--evidence", self.directory, "--plan-sha256", self.pin,
               "--receipts-sha256", self.index]
        result = subprocess.run(cmd, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(parse(result.stdout), {"record_status": {"MEASURED": 1}, "scored": False})
        self.rows.write_bytes(b"{}\n")
        result = subprocess.run(cmd, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"line 1", result.stderr)

    def test_count_and_times(self):
        self.reject("measurement", "ended_at", "2026-01-01T12:34:00+01:99", "invalid timezone")
        self.row.update(metric_id="MET-COR-001")
        self.row["measurement"].update(unit="cases", value=1.5)
        with self.assertRaisesRegex(ValueError, "non-integral count"):
            validate(self.row, self.contract, self.store)

    def test_stream(self):
        row = canonical(self.row) + b"\n"
        self.rows.write_bytes(row)
        summary = read_rows(self.rows, self.contract, self.store)
        self.assertEqual(summary, {"record_status": {"MEASURED": 1}, "scored": False})
        self.rows.write_bytes(row * 2)
        with self.assertRaisesRegex(ValueError, "duplicate raw sample"):
            read_rows(self.rows, self.contract, self.store)
        self.rows.write_bytes(row)
        self.store.receipts.add("0" * 64)
        with self.assertRaisesRegex(ValueError, "incomplete evaluator"):
            read_rows(self.rows, self.contract, self.store)


if __name__ == "__main__":
    Records.root = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)
