# Raw record validation

Validate one UTF-8 JSON object per line against the v0.1.0 contract and a separately supplied evidence batch. The only successful output is a count by raw status and `"scored": false`. A valid batch can contain failures, unresolved obligations, or no measurements at all. No code in this directory awards a benchmark point or marks a requirement complete.

## Run

From the repository root, set `PACKAGE` to the extracted directory containing `package_manifest.json`. The validator pins the SHA-256 of the original manifest and checks every listed file, including the schema and all catalogs. Keep the original package read-only. A contract change needs a separately reviewed version.

```sh
uv sync --project evaluation/records --frozen
uv run --project evaluation/records --offline --frozen python evaluation/records/test_records.py "$PACKAGE"
uv run --project evaluation/records --offline --frozen python evaluation/records/validate.py "$PACKAGE" "$ROWS" \
  --evidence "$STORE" --plan-sha256 "$PLAN" --receipts-sha256 "$RECEIPTS"
```

Use Python 3.11 or newer on Linux. The first command fetches the evaluator dependencies from the locked package set. The next two can run offline. Set `ROWS` to a JSONL file. Files containing only `BLOCKED`, `NOT_RUN` or `NOT_APPLICABLE` placeholders need no evidence options. Their digests are checked for syntax only. Keep unavailable measurements null, with an exclusion reason for blocked and inapplicable rows. A zero denominator also requires a null value and an explicit reason. Never convert an undefined rate to zero.

## Evaluator handoff

This directory defines an ingestion format for the evaluator. No evaluator authority or M0 freeze ships with the validator. The evaluator must hold the whitelisted validator revision, original contract, store and both pins outside the candidate's control. Never take the pins from the implementation under review.

1. Before execution, freeze a plan. The plan object contains `contract_digest` (SHA-256 of the package manifest), `dependencies` (a nonempty flat list of digests of all transitive policy inputs) and `cells`. Each cell contains `requirements` (a nonempty list of registered requirement IDs) and `policy`. The [policy projection](evidence.py) defines the required structure. It includes case, metric, build settings, target, cache states, inputs, expected output, evaluator and applicable agent or fault identities. An independent evaluator constructs these fields from the frozen design. Never infer the plan from candidate results. Keep the resolved source, oracle, checker, assumption and policy dependency lists under independent review. Set `PLAN` to the plan file's SHA-256.
2. Write the plan pin to each raw row's `inputs.suite_manifest_digest`. Use a separate row for every sample, including warmups. The tuple of run, case, metric and sample index is unique within a batch. Use separate run IDs for different implementations, arms and repetitions which otherwise share the same tuple. Keep failures with the observed oracle result. An instrument failure uses `HARNESS_FAILURE`, a null value, the reason and a raw log.
3. After each run, the evaluator creates a receipt with `claim_digest` and a nonempty `dependencies` list. Compute the claim by setting only `oracle.evidence_digest` to null and hashing the complete canonical row using [claim_digest](evidence.py). Canonicalization uses Python JSON with sorted keys, ASCII escapes, finite numbers and compact separators. Use integer counts and ordinary finite floating-point quantities. Include independent oracle, proof checker and native byte binding evidence as applicable in the receipt closure. Hash the receipt and set `oracle.evidence_digest` to that digest.
4. The evaluator freezes the post-run index with fields `plan` (the plan pin) and `receipts` (all distinct expected receipt digests, including failures). Set `RECEIPTS` to the index SHA-256. Missing and unregistered receipts fail validation. Keep the pre-run plan and post-run index pins in separately authenticated records.
5. `STORE` is a read-only flat directory. Every supplied digest, including the pins and declared closure entries, names a regular file by its 64-character lowercase SHA-256. Hash exact bytes. The validator reads these files as data. No uploaded artifact is executed. The [tests](test_records.py) construct temporary synthetic batches to exercise the format.

## Checks and limits

The validator rejects unknown or duplicate JSON fields, nonfinite numbers, unknown cases, metrics from the wrong suite, unit mismatches, invalid time order, missing provenance, inconsistent quotients, mismatched agent totals and incompatible fault outcomes. It requires timezone-qualified ISO 8601 timestamps with at most six fractional digits. Measured fractions, ratios and rates report numerator and denominator. The fitted memory slope and sampled-fault confidence bound are derived statistics, so their raw ingredients belong in the trace. Instrument and dependency details remain explicit even if the evaluator must declare an inapplicable component.

Verified profiles require source, checker and matching approved assumption digests. Machine verification also requires executable or object bytes. Use `additional_profiles` for `HARDENED` and `PQ_PROFILE`. The raw schema permits these as primary labels, but section 4 defines them as additive. A standalone assumption cannot establish a pass. A failed or unresolved row stays visible for accounting. An accepted incorrect agent artifact remains a recorded failure.

The evaluator still needs to check actual proof certificates, assembly and source correspondence, omitted dependencies, withheld coverage, budget enforcement across the full event log, completeness across runs and statistical eligibility. Blob hashes cannot authenticate their own issuer or establish the truth of a measurement. Independent pin custody and separate evaluation remain necessary.
