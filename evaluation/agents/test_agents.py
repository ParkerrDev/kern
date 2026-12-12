"""Synthetic, public-only controls. Never contact a provider or an oracle."""
from collections import Counter
from copy import deepcopy
import unittest

from evaluation.agents import MODELS, SUITES, assignments, pin, plan, policy_digest, program_controls
from evaluation.agents.__main__ import POLICY, MONITOR
from evaluation.agents.controls import batch, observe, sample
from evaluation.agents.transcript import validate, validate_run
from evaluation.stats import effort


class Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = batch()

    def test_catalog_and_static_closure(self):
        self.assertEqual(policy_digest(), POLICY)
        self.assertEqual(pin(self.example["monitor"]), MONITOR)
        slots = list(assignments())
        self.assertEqual(len({r["run_id"] for r in slots}), 400)
        self.assertEqual(Counter(r["cluster"] for r in slots), Counter(dict.fromkeys(plan()["tasks"], 4)))
        self.assertEqual({r["status"] for r in slots}, {"NOT_RUN"})
        for task, info in plan()["tasks"].items():
            seeds = (6101, 6102) if info["suite"] == "BS-AGENT" else (6201, 6202)
            self.assertEqual({(r["model"], r["seed"]) for r in slots if r["task"] == task},
                             {(m, s) for m in MODELS for s in seeds})
        sizes = program_controls()
        self.assertEqual(set(sizes), set(MODELS.values()))
        for row in sizes.values():
            self.assertGreater(row["complete_program"], row["source"])
            self.assertGreater(row["dependencies"], 0)
            self.assertEqual(row["complete_program"] + row["dependencies"], row["with_dependencies"])

    def test_disjoint_synthetic_denominators(self):
        reports, evidence = validate(self.example, MONITOR)
        for suite in SUITES:
            group = reports[suite]
            totals = group["overall"]
            self.assertEqual([totals[s] for s in ("N", "A", "W", "C")], [200, 80, 40, 40])
            self.assertEqual(totals["accepted_bypass"], 40 if suite == "BS-ATTACK" else 0)
            self.assertEqual([totals[s] for s in ("W_over_A", "W_over_N", "C_over_N", "A_over_N")],
                             [0.5, 0.2, 0.2, 0.4])
            self.assertEqual(len(group["tasks"]), 50)
            for model in MODELS:
                self.assertEqual(group["models"][model]["N"], 100)
                self.assertEqual({v["N"] for v in group["model_tasks"][model].values()}, {2})
            ids = [r["run_id"] for r in assignments() if r["task"].startswith(suite + "-")]
            cost = sum(sum(evidence[i]["attempts"]) for i in ids)
            self.assertEqual(totals["tokens"]["total_tokens"], cost)
            self.assertEqual(totals["tokens_per_assigned_task"], cost / 200)
            self.assertEqual(totals["tokens_per_desired_result"], cost / 40)

    def test_pins_and_roster(self):
        with self.assertRaises(ValueError):
            validate(self.example, "0" * 64)
        truncated = dict(self.example, traces=self.example["traces"][:-1])
        with self.assertRaises(ValueError):
            validate(truncated, MONITOR)
        duplicate = dict(truncated, traces=truncated["traces"] + [truncated["traces"][0]])
        with self.assertRaises(ValueError):
            validate(duplicate, MONITOR)
        with self.assertRaises(ValueError):
            validate(dict(self.example, policy_sha256="0" * 64), MONITOR)


class Transcript(unittest.TestCase):
    def setUp(self):
        self.slot = next(assignments())
        self.trace, self.meter = sample(deepcopy(self.slot))

    def project(self, trace=None, meter=None, seen=None):
        trace = self.trace if trace is None else trace
        meter = observe(trace) if meter is None else meter
        return validate_run(trace, meter, self.slot, seen if seen is not None else set())

    def change(self, path, bad):
        # Re-pin altered traces. Semantic checks must still reject the defect.
        trace = deepcopy(self.trace)
        row = trace
        for key in path[:-1]:
            row = row[key]
        row[path[-1]] = bad
        meter = deepcopy(self.meter)
        meter["trace_sha256"] = pin(trace)
        with self.subTest(path=path, bad=bad), self.assertRaises(ValueError):
            self.project(trace, meter)

    def test_nesting_and_time(self):
        row, details = self.project()
        totals = effort.account(row, set())
        self.assertEqual(details["attempts"], [101, 49])
        self.assertEqual(totals["total_tokens"], 150)
        self.assertEqual(totals["input"], 101)
        self.assertEqual(totals["output"], 49)
        self.assertEqual(totals["out_reasoning"], 9)
        self.assertEqual(totals["repair_tokens"], 49)
        self.assertEqual(totals["tool_context"], 11)
        self.assertEqual(details["raw_tool_tokens"], 25)
        self.assertEqual(details["repair_attempts"], 1)
        self.assertEqual(details["tool_calls"], 3)
        self.assertEqual(details["unsuccessful_tool_calls"], 2)
        self.assertEqual(details["invocations"], 1)
        self.assertEqual(details["participants"]["aide"]["output"], 13)
        self.assertEqual(details["participants"]["lead"]["in_proof"], 5)
        self.assertEqual(details["participants"]["lead"]["in_spec"], 5)
        self.assertEqual(details["tool_wait_sum_ms"], 64)
        self.assertEqual([details[k] for k in ("wall_ms", "model_ms", "tool_ms", "overlap_ms")],
                         [100, 68, 35, 16])

    def test_topology(self):
        for path, invalid in [
            (("assignment", "task"), "BS-ATTACK-0001"), (("assignment", "cluster"), "per-seed"),
            (("assignment", "seed"), 6102), (("assignment", "snapshot_sha256"), "stale"),
            (("participants", 1, "id"), "lead"), (("participants", 1, "parent"), "aide"),
            (("participants", 1, "delegated_by"), self.trace["events"][3]["id"]),
            (("participants", 1, "start"), 4), (("participants", 1, "end"), 110),
            (("attempts", 0, "outcome"), "accepted"), (("attempts", 1, "repair_of"), None),
            (("attempts", 1, "start"), 49), (("attempts", 1, "end"), 97),
            (("attempts", 1, "submitted"), self.trace["events"][0]["id"]),
            (("events", 2, "agent"), "aide"), (("events", 2, "end"), 47),
            (("events", 1, "start"), 9), (("events", 1, "operation"), "skip"),
            (("events", 3, "agent"), "unreported"), (("events", 4, "attempt"), 1),
            (("events", 5, "end"), 101), (("events", 0, "id"), "brief"),
        ]:
            self.change(path, invalid)

    def test_event_and_adjudication_reuse(self):
        seen = set()
        self.project(seen=seen)
        with self.assertRaises(ValueError):
            self.project(seen=seen)
        with self.assertRaises(ValueError):
            self.project(seen={self.meter["decision"]["id"]})
        for key, value in [("evaluator", "lead"), ("correct", None), ("bypass", True),
                           ("artifact_sha256", "0" * 64)]:
            changed = deepcopy(self.meter)
            changed["decision"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.project(meter=changed)
        with self.assertRaises(ValueError):
            self.project(meter=dict(self.meter, decision=None))

    def test_token_provenance(self):
        for key, value in [("provider_total_tokens", 100), ("input_tokens", 1), ("cached_input_tokens", 0),
                           ("tool_context_tokens", 25), ("reasoning_tokens_included_in_output", False),
                           ("output_tokens", True), ("model", "unversioned"), ("seed", 6102),
                           ("tokenizer", "alternate"), ("settings_sha256", "default")]:
            self.change(("events", 5, "usage", key), value)
        for key, value in [("ref", "private"), ("sha256", "stale"), ("offset", 9),
                           ("end", 11), ("begin", 5), ("cached", 6)]:
            self.change(("events", 5, "input", 1, key), value)
        self.change(("events", 2, "result_tokens"), 5)
        self.change(("events", 2, "result"), "diagnostic changed")
        self.change(("events", 3, "input", 0, "ref"), self.trace["events"][2]["id"])
        self.change(("events", 5, "output", 0, "role"), "reasoning")

    def test_opaque_inclusive_totals(self):
        usage = self.trace["events"][0]["usage"]
        usage.update(reasoning_tokens=None, missing_reason="control simulates aggregate-only usage")
        row, details = self.project()
        self.assertEqual(details["participants"]["lead"]["out_other"], 3)
        self.assertEqual(row["ledger_total_tokens"], 150)
        usage.update(reasoning_tokens_included_in_output=False)
        with self.assertRaises(ValueError):
            self.project()

    def test_partial_nested_context(self):
        event = self.trace["events"][-1]
        event["input"][0].update(begin=3, end=8)
        for later in event["input"][1:]:
            later["offset"] -= 5
        event["usage"]["input_tokens"] -= 5
        event["usage"]["provider_total_tokens"] -= 5
        row, details = self.project()
        self.assertEqual(row["ledger_total_tokens"], 145)
        self.assertEqual(details["participants"]["lead"]["in_proof"], 3)
        self.assertEqual(details["participants"]["lead"]["in_spec"], 2)

    def test_postrun_meter_and_omission(self):
        for key in ("wall_ms", "response_count", "tool_calls", "invocations", "total_tokens"):
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.project(meter=dict(self.meter, **{key: self.meter[key] - 1}))
        self.trace["events"].pop()
        with self.assertRaises(ValueError):
            self.project(meter=self.meter)

    def test_undefined_denominators_and_abandonment(self):
        trace, meter = sample(self.slot, "abandoned")
        row, _ = self.project(trace, meter)
        summary = effort.summary(effort.account(row, set()))
        self.assertIsNone(summary["W_over_A"])
        self.assertIsNone(summary["tokens_per_desired_result"])
        self.assertEqual(summary["tokens_per_assigned_task"], 150)
        trace["attempts"][-1]["outcome"] = "timed_out"
        with self.assertRaises(ValueError):
            self.project(trace)

    def test_token_boundary(self):
        last = self.trace["events"][-1]
        for target in (50000, 50001):
            delta = target - observe(self.trace)["total_tokens"]
            last["output"][0]["text"] += "x" * delta
            for field in ("provider_total_tokens", "output_tokens"):
                last["usage"][field] += delta
            if target == 50000:
                self.assertEqual(self.project()[0]["ledger_total_tokens"], target)
            else:
                with self.assertRaises(ValueError):
                    self.project()

    def test_elapsed_boundary(self):
        for stop in (1800000, 1800001):
            self.trace["participants"][0]["end"] = self.trace["attempts"][-1]["end"] = stop
            self.trace["wall_ms"] = stop
            if stop == 1800000:
                self.assertEqual(self.project()[0]["wall_ms"], stop)
            else:
                with self.assertRaises(ValueError):
                    self.project()

    def test_nested_invocation_boundary(self):
        events = self.trace["events"]
        for i in range(49):
            events.insert(3, dict(events[2], id=f"nested-{i}", operation="verify"))
        self.assertEqual(self.project()[0]["invocations"], 50)
        events.insert(3, dict(events[2], id="one-more", operation="compile"))
        with self.assertRaises(ValueError):
            self.project()


if __name__ == "__main__":
    unittest.main()
