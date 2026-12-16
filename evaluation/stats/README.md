# Evaluator statistics

This Python 3.10+ module calculates descriptive statistics on evaluator-owned JSON projections. Run it from the repository root. It has no third-party dependencies.

```sh
python3 -m unittest discover -s evaluation/stats -v
python3 -m evaluation.stats plan.json observations.json \
  --plan-sha256 "$APPROVED_PLAN_SHA256" --contract "$CONTRACT_DIRECTORY"
```

The tests use artificial counts and timings only. A successful command means the arithmetic finished. It confers no acceptance status.

The evaluator must independently validate raw result records, bind the observation projection to those records, retain the full run order, check matching work and freeze the analysis plan **before** collecting data. The digest must come from that protected plan. A hash supplied by the implementation author offers no protection against rewriting the plan. The command reports both input digests. M1 selectors come from the hash-pinned v0.1.0 contract. `paired` and `programs` do not require `--contract`.

Keep one target, machine, track, cache condition, familiarity cohort and model-settings policy per plan. Archive the exact Python version, tool source and input order for replay. The calculator does not collect raw events, establish independence, validate clocks or hardware, authenticate receipts or adjudicate correctness. It never removes an observation. Preserve invalid runs in the original evidence and document any authorized instrument exclusions and sensitivity analysis upstream. An incorrect program cannot earn a timing by dropping a row.

## Timing observations

| Plan target | Other required plan fields | Observations keyed by case ID |
| --- | --- | --- |
| `M1-NOOP`, `M1-EDIT`, `M1-CLEAN`, `M1-START` | `machine` = `H1`, `platform` = `x86_64-linux-gnu` | Arrays of `run_id` (unique string), `profile`, `oracle_ok` (true) and positive `wall_ms` |
| `M1-RUN` | Same machine and platform, `profile` and `baseline_profile` = `optimized`, `baseline` = `Rust` | All 47 selected cases, each an array of paired blocks |
| `paired` | `cells` listing the complete preregistered family of unique cell names | Each cell maps to an array of paired blocks |

A paired block has a unique string `block` within the case, `first` equal to `candidate` or `baseline`, strictly positive measured values `candidate` and `baseline` in the same units, and both `candidate_ok` and `baseline_ok` true. Record both execution orders, preserving the actual randomized schedule. Plan the order and warmups separately from the analysis seed.

Each case needs at least 30 independent pairs. Nearest ranks use the one-based ceiling of the requested fraction times sample count. A p95 needs at least 100 observations per case and profile. A p99 needs 10,000. Below those counts the corresponding tail is null. The four latency targets require p95, so insufficient coverage rejects the projection.

The estimator averages the log of each candidate/baseline ratio within a case, then exponentiates. For `M1-RUN` the aggregate averages the 47 log means with equal weights. The bootstrap draws 10,000 times with seed 20261212. Every draw resamples whole pairs within each case and retains the fixed case inventory. The supplied output includes the central 95% percentile interval and proposed simultaneous Bonferroni intervals, using tail probability 0.025 divided by the number of comparisons. The core family includes the aggregate. Invert the upper ratio bound to get a lower speedup bound. A family larger than 250 gets null simultaneous intervals because the specified resample count cannot resolve its tails. Do not split a family after observing results.

These intervals are estimates. The simultaneous procedure requires advance registration, suitable sampling and a single final look. It does not authorize a claim by itself.

## Agent observations

Plans specify `target` of `M1-AGENT` or `M1-ATTACK`, `models` as two distinct pinned version IDs, `languages` as an array containing `Metal Lang` and optionally `Rust`, and `familiarity` as `cold` or `familiarized`. Each language key in the observations maps to exactly 200 runs. The module checks the task and seed inventory from the contract.

Each run records the following fields.

| Fields | Meaning |
| --- | --- |
| `task`, `model`, `seed` | One assignment. Both model versions run both seeds for every task. |
| `outcome` | `accepted`, `rejected`, `abandoned` or `timed_out` |
| `independently_correct`, `adjudication_id`, `accepted_bypass` | Independent Boolean decision and receipt ID on acceptance. Otherwise correctness is null. The bypass flag is always Boolean. |
| `wall_ms`, `invocations` | Whole-run elapsed milliseconds and count of compile/check/verify invocations, both nonnegative integers |
| `turns`, `provider_response_count`, `ledger_total_tokens` | All participating agents' provider turns, reconciled with independently collected counts and totals |

One provider turn has a globally unique `response_id`, an `agent_id`, a Boolean `repair` flag, and these usage fields.

- `input_tokens` includes `cached_input_tokens` and `tool_context_tokens`. These subsets may overlap.
- `output_tokens` follows the provider receipt. Add `reasoning_tokens` exactly once if `reasoning_tokens_included_in_output` is false. A missing reasoning breakdown requires inclusive output and a `missing_reason`. In that case use null for `reasoning_tokens` and place unattributed inclusive output in `other`. The report counts such turns.
- `provider_total_tokens` equals input plus normalized output. Every quantity is a nonnegative integer.
- `input_parts` partitions input into `request`, `spec`, `proof`, `documents`, `tools`, `diagnostics` and `other`. Assign diagnostics separately from other tool context. Their sum reconciles to `tool_context_tokens`.
- `output_parts` partitions normalized output into `source`, `spec`, `proof`, `tools`, `reasoning` and `other`. Include every category. The cache, context and repair counters are descriptive subsets of the same effort.

Exceeding 50,000 tokens, 1,800,000 milliseconds or 50 invocations rejects the cohort. Keep all failed and abandoned runs in the ledger. The report gives counts N, A, C, W, all four proportions, total effort per assignment and total effort per independently correct result. Undefined denominators produce null. Results are broken down by model, family, task and model-task pair.

For paired useful cohorts, the descriptive interval for the completion difference samples whole tasks 10,000 times. It keeps both seeds, both models and both languages together on every task draw. The finite M1 matrix never establishes the 100x rare-event claim. That claim requires a separate preregistered powered study with joint risk and completion bounds. Zero Rust errors leave the relative risk undefined.

## Complete programs

The `programs` target accepts a `tokenizers` array of at least two pinned IDs and a `programs` map from each program ID to a map of canonical path to role. Allowed roles are `source`, `spec`, `proof`, `config`, `glue` and `dependency`. Observations map program ID to an array of objects with `path` and a `tokens` map from each tokenizer ID to an integer count. Every expected path must occur once per program. The evaluator resolves symlinks and shared dependencies, checks the complete closure and obtains counts using the pinned tokenizer builds. The module reports source alone, complete program, dependencies and combined count separately for each tokenizer. Static program length never substitutes for actual task effort.

See [test_stats.py](test_stats.py) for concrete projection constructors and refusal tests.
