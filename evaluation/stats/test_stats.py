"""Artificial data exercises arithmetic only. Never emit acceptance records."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from evaluation.stats import load
from evaluation.stats import effort, timings


def paired(n=30, scale=1):
    return [dict(block=str(i), first="candidate" if i % 2 else "baseline",
                 candidate=(i + 1) * scale, baseline=i + 1,
                 candidate_ok=True, baseline_ok=True) for i in range(n)]


def turn(i):
    return dict(agent_id="author", response_id=str(i), input_tokens=20, output_tokens=10,
                cached_input_tokens=12, tool_context_tokens=4, reasoning_tokens=3,
                reasoning_tokens_included_in_output=True, provider_total_tokens=30,
                input_parts=dict(request=5, spec=2, proof=2, documents=4,
                                 tools=2, diagnostics=2, other=3),
                output_parts=dict(source=3, spec=1, proof=1, tools=1, reasoning=3, other=1),
                repair=False)


def run(i):
    return dict(turns=[turn(i)], ledger_total_tokens=30, provider_response_count=1,
                task=str(i // 4), model="alpha" if i % 4 < 2 else "beta", seed=i % 2,
                wall_ms=123, invocations=1, outcome="accepted", independently_correct=True,
                accepted_bypass=False, adjudication_id=f"independent-{i}")


class Timings(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(timings.rank(list(range(1, 101)), 95), 95)
        self.assertEqual(timings.rank(list(range(1, 102)), 95), 96)
        with self.assertRaises(ValueError):
            timings.distribution(range(1, 30))
        self.assertIsNone(timings.distribution(range(1, 100))["p95"])
        self.assertIsNone(timings.distribution(range(1, 10000))["p99"])
        self.assertEqual(timings.distribution(range(1, 10001))["p99"], 9900)

    def test_unsafe_timing_inputs(self):
        for change in (dict(candidate_ok=False), dict(baseline_ok=False), dict(candidate=0),
                       dict(baseline=float("inf")), dict(candidate=True), dict(block="1")):
            rows = paired()
            rows[0].update(change)
            with self.assertRaises(ValueError):
                timings.paired_logs(rows)
        with self.assertRaises(ValueError):
            timings.ratios({"a": paired()}, ["a", "b"], False)

    def test_latency_isolated(self):
        cases = {"one": dict(parameters=dict(optimization_profile="fast"))}
        rows = [dict(run_id=str(i), profile="fast", oracle_ok=True, wall_ms=i + 1)
                for i in range(100)]
        def calculate():
            return timings.latency({"one": rows}, dict(case_ids=["one"]), cases, "M1-EDIT")
        self.assertEqual(calculate()["cases"]["one"]["p95"], 95)
        rows[0]["profile"] = "optimized"
        with self.assertRaises(ValueError):
            calculate()
        rows.pop(0)
        with self.assertRaises(ValueError):
            calculate()

    def test_paired_resampling(self):
        cells = {"a": paired(), "b": paired()}
        cells["a"][-1]["candidate"] = 9000
        first = timings.ratios(cells, ["a", "b"], False)
        self.assertEqual(first, timings.ratios(cells, ["b", "a"], False))
        a = first["cells"]["a"]
        self.assertEqual(a["candidate"]["worst"], 9000)
        self.assertGreater(a["ratio"], 1)
        self.assertGreaterEqual(a["simultaneous95"][1], a["pointwise95"][1])
        self.assertEqual(first["cells"]["b"]["pointwise95"], [1, 1])
        self.assertIsNone(timings.bounds(0, [0] * 10000, 251)["simultaneous95"])
        large = timings.ratios({"b": cells["b"]}, ["b"], False, draws=30000)
        self.assertEqual(large["draws"], 30000)
        self.assertEqual(timings.bounds(0, [0] * large["draws"], 270)["simultaneous95"], [1, 1])

    def test_equal_cases_with_unequal_block_counts(self):
        cells = {str(i): paired() for i in range(47)}
        cells["0"] = paired(60, 2)
        report = timings.ratios(cells, list(cells), True)
        self.assertEqual(report["family_size"], 48)
        self.assertAlmostEqual(report["aggregate"]["ratio"], 2 ** (1 / 47))
        self.assertAlmostEqual(report["aggregate"]["simultaneous95"][1], 2 ** (1 / 47))


class Accounting(unittest.TestCase):
    def test_receipts(self):
        row = run(1)
        extra = turn(2)
        extra.update(agent_id="reviewer", output_tokens=7, repair=True,
                     reasoning_tokens_included_in_output=False)
        row.update(turns=[turn(1), extra], ledger_total_tokens=60, provider_response_count=2)
        seen = set()
        stats = effort.account(row, seen)
        self.assertEqual((stats["total_tokens"], stats["cached_input"], stats["out_reasoning"],
                          stats["repair_tokens"]), (60, 24, 6, 30))
        with self.assertRaises(ValueError):
            effort.account(row, seen)
        extra.update(reasoning_tokens=None)
        with self.assertRaises(ValueError):
            effort.usage(extra)
        extra.update(output_tokens=10, reasoning_tokens_included_in_output=True,
                     missing_reason="provider only discloses inclusive totals")
        extra["output_parts"].update(reasoning=0, other=4)
        self.assertEqual(effort.usage(extra)["undisclosed_reasoning_turns"], 1)

    def test_incomplete_evidence(self):
        for change in (dict(wall_ms=1800001), dict(invocations=51),
                       dict(independently_correct=None), dict(provider_response_count=2),
                       dict(ledger_total_tokens=1), dict(accepted_bypass=True)):
            row = run(1)
            row.update(change)
            with self.assertRaises(ValueError):
                effort.account(row, set())
        row = run(1)
        row["turns"][0]["input_parts"]["tools"] = 0
        with self.assertRaises(ValueError):
            effort.account(row, set())

    def test_rejections_no_denominator(self):
        row = run(7)
        row.update(outcome="timed_out", independently_correct=None)
        stats = effort.summary(effort.account(row, set()))
        self.assertIsNone(stats["W_over_A"])
        self.assertIsNone(stats["tokens_per_desired_result"])
        self.assertEqual(stats["tokens_per_assigned_task"], 30)

    def test_balanced_clusters_and_failures(self):
        templates = {str(i): dict(seeds=[0, 1], task_family="trial") for i in range(50)}
        rows = [run(i) for i in range(200)]
        def calculate():
            return effort.cohort(rows, templates, ["alpha", "beta"], set())
        ref, ref_clusters = calculate()
        for row in rows[:40]:
            row.update(outcome="abandoned", independently_correct=None)
        rows[-1]["independently_correct"] = False
        test, clusters = calculate()
        overall = test["overall"]
        self.assertEqual(overall["W_over_A"], 1 / 160)
        self.assertEqual(overall["W_over_N"], 1 / 200)
        self.assertEqual(overall["tokens_per_desired_result"], 6000 / 159)
        comparison = effort.compare(test, ref, clusters, ref_clusters)
        self.assertEqual(comparison["completion_change_pointwise"]["task_clusters"], 50)
        self.assertIsNone(comparison["risk_ratio"])
        self.assertEqual(comparison["X_SLOP100"], "INCONCLUSIVE")
        rows.pop()
        with self.assertRaises(ValueError):
            calculate()

    def test_program_closure(self):
        roles = dict(app="source", rules="spec", lib="dependency")
        plan = dict(tokenizers=["one", "two"], programs={"cli": roles})
        files = [dict(path=path, tokens=dict(one=3, two=4)) for path in roles]
        result = effort.programs(plan, {"cli": files})["cli"]["two"]
        self.assertEqual((result["source"], result["complete_program"],
                          result["with_dependencies"]), (4, 8, 12))
        with self.assertRaises(ValueError):
            effort.programs(plan, {"cli": files + [files[0]]})
        with self.assertRaises(ValueError):
            effort.programs(plan, {"cli": files[:-1]})

    def test_command_refuses_altered_plan(self):
        with tempfile.TemporaryDirectory() as folder:
            plan = Path(folder) / "plan.json"
            observations = Path(folder) / "observations.json"
            plan.write_text(json.dumps(dict(target="paired", cells=["trial"])))
            observations.write_text(json.dumps({"trial": paired()}))
            args = [sys.executable, "-m", "evaluation.stats", plan, observations,
                    "--plan-sha256", load(plan)[1]]
            report = json.loads(subprocess.check_output(args))
            self.assertEqual(report["observations_sha256"], load(observations)[1])
            self.assertEqual(report["result"]["cells"]["trial"]["ratio"], 1)
            plan.write_text("{}")
            failed = subprocess.run(args, capture_output=True)
            self.assertEqual(failed.returncode, 2)
            self.assertIn(b"digest mismatch", failed.stderr)
            self.assertEqual(failed.stdout, b"")

    def test_digest_and_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.json"
            path.write_text('{"a":1}')
            with self.assertRaises(ValueError):
                load(path, "0" * 64)
            path.write_text('{"a":1,"a":2}')
            with self.assertRaises(ValueError):
                load(path)


if __name__ == "__main__":
    unittest.main()
