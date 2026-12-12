# Finite fault controls

This external harness checks the mechanics of the eight mandatory [fault profiles](../catalog/fault_profiles.json) on disclosed synthetic fixtures. It never takes a candidate binary, production data or a target filesystem as input. It mutates anonymous temporary records and isolated in-memory byte sequences. All candidate statuses remain `NOT_RUN`.

## Run

Use Linux and Python 3.11 or newer from the project root. The runner needs only the standard library.

```sh
python3 evaluation/faults/test_faults.py
python3 evaluation/faults/campaign.py plan
python3 evaluation/faults/campaign.py control
```

Restrict a run with one or more `--profile` arguments. A plan fixes source digests, fixture digests, checkpoint or event inventories, trial counts, expected semantics and a one-second deadline per synthetic operation. Its first JSON line includes the SHA-256 of its canonical plan. Reuse that digest with `--expect-plan` to reject changed inputs before exercising the selected profiles.

```sh
mkdir -p build
python3 evaluation/faults/campaign.py plan --profile FLT-001 > build/fault-plan.json
binding=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["sha256"])' < build/fault-plan.json)
python3 evaluation/faults/campaign.py control --profile FLT-001 \
  --expect-plan "$binding" --trace > build/fault-controls.jsonl
```

A source or plan change creates a different digest. The digest permits replay comparisons. It supplies no authorization, independent custody or official freeze.

## Control inventory

| Profile | Variants | Independent expectation |
| --- | ---: | --- |
| FLT-001 | 33,280 | Every bit in a 64-byte and a 4,096-byte record, including each tag and length field. Recover every byte exactly. |
| FLT-002 | 130,816 | All unordered pairs of bits of the 64-byte record. Repair 32,512 same-copy pairs and refuse the 98,304 cross-copy pairs. |
| FLT-003 | 6 | Three allocation events under both failure modes. Keep the old committed value on failure. |
| FLT-004 | 48 | Each legal injected error and each shorter positive transfer at five read, write and sync events, once and as a suffix. |
| FLT-005 | 16,872 | Sixteen before/after snapshots. Enumerate prefix lengths and write orders, including overlaps and dropped writes. |
| FLT-006 | 1,050 | Interrupt every declared recovery event for each of three recovery branches, then retry a clean restart. |
| FLT-007 | 10,920 | Five synthetic envelopes. Every one-bit inversion, every shorter prefix, and six valid but unrelated replacements per role. |
| FLT-010 | 20,028 | 28 fixed integer sequences and two distributions of 10,000 samples each. These are input variants with no hardware injections. |

There are 192,992 simulated fault trials, 20,028 ordinary input variants and 27 additional healthy checks. Per-trial observations distinguish exact correction, ordinary correct output, detected failure, silent wrong success, timeout, harness failure and nonactivation. The control process returns nonzero for missing coverage, missing required recovery, contract violations, incorrect successful results, missed healthy controls, false alarms, harness errors, exceeded deadlines or statistical alerts.

## What the controls establish

[Record reader](records.py). A record has four equally sized copies, each containing a tag, encoded payload length and the same bytes. The reader gets only its file descriptor and encoded width. A three-of-four quorum can rewrite a discrepant copy. The observer reads back the injected bytes before consumption and compares the resulting complete record and semantic output to a separate pristine source. The only injection boundary is immediately before the read. Files are temporary. This does not exercise loss across real power failure. Three matching damaged copies or a damaged voter remain outside the correction model.

[Event adapters](workflows.py). The copy workflow uses private staging and one commit. It retries one interruption and advances exactly by the count returned on short progress. A suffix keeps injecting the selected outcome while it is legal and otherwise uses the first documented error of that operation. The error path has its own allocation. It appears in traces and is subject to a suffix without entering the healthy index set.

[Crash oracle](storage.py). The virtual medium has a previous slot, a staged slot and an eight-byte selector. Four overlapping writes build the staged slot. A completed data barrier precedes publication, and the selector barrier precedes acknowledgement. Pending ranges admit distinct lengths from 0, 1, half rounded down, length minus one and full length. Four 64-byte ranges produce 7,889 ordered variants per affected checkpoint. The observer checks the recovered semantic bytes against old and new values, restricts their visibility by checkpoint and checks repeatability after restart. A secondary failure tests the old slot, new slot and torn-selector repair branches. No real device, filesystem or process crash is implied.

[Artifact consumer](records.py). Source, proof, object, cache and metadata are inert envelopes. The integrity header and exact dependency, target, checker, claim and revision identities are checked before reuse. The substitution inventory is built before mutation. This exercises binding and integrity checks only. It cannot verify the semantics of an actual proof or authenticate an arbitrary replacement.

[Input oracle](extremes.py). The workload accepts up to 64 comma-separated canonical signed decimal i64 values. An empty sequence is valid. Invalid bytes and out-of-range values or prefix sums must be rejected. The independent oracle uses a regular expression and mathematical prefix sums. The consumer scans digits and checks overflow before addition. Floating point is outside this control. The two seeded streams each use ten seeds and 1,000 samples per seed. They test counts of rare nonzero inputs against equal-tailed binomial intervals with familywise alpha 0.05 and Bonferroni correction. The plan reports power at a doubled occurrence probability. These intervals check a generator model. They do not estimate a production fault rate.

## Evidence boundary

The optional trace records profile, ordinal, healthy flag, trial selector, outcome, activation, contract status and details. Its digest excludes timings for reproducibility. Timing fields cover the external controls, with cumulative process peak RSS. The one-second deadline flags a returned slow operation and does not preempt arbitrary code. Hardware injections are always zero. The research profiles FLT-008 and FLT-009 remain separate.

Official execution still requires evaluator-controlled inventories, independent trust roots, shipped-component bindings, receipt validation, actual workload traces, protection overhead, separate detection and recovery latency and a frozen platform. These controls establish neither LAW-023 nor LAW-024 for the compiler or any utility.
