# Public agent accounting controls

Run from the repository root with Python 3.11 or newer. The commands work offline. No model, developer task, benchmark solution, oracle or adjudicator is accessed.

```sh
python3 -m unittest discover -s evaluation/agents -v
python3 -m evaluation.agents plan
python3 -m evaluation.agents control
```

`plan` lists the full public assignment matrix. `control` checks a deterministic synthetic batch against its pinned monitor and prints a compact accounting report. Add `--details` for per-run costs, participant totals and the task and model breakdowns. Every control remains `NOT_RUN` for acceptance. All decisions and token counts in the demonstration are synthetic, including the intentionally incorrect, rejected, abandoned and timed out examples.

To test the JSON export and reader on Linux without retaining a file, run

```sh
python3 -m evaluation.agents example | python3 -m evaluation.agents check /dev/stdin \
  --monitor-sha256 07194d30f6272fbd0d08393310e1635b049ef6f18d3ff793767db34c4e404168
```

## Scope of the plan

The [contract loader](../contract.py) checks the supplied catalog against the original package manifest. Each public plan entry binds one template ID, family, cluster, public input and synthetic starting snapshot. The assignment ID hashes the plan, template, model and seed. A cluster is one task across both model versions and both seeds. Seeds and repairs never become new task clusters.

| Suite | Tasks | Seeds | Model slots | Assignments |
| --- | ---: | --- | ---: | ---: |
| BS-AGENT | 50 | 6101 and 6102 | 2 | 200 |
| BS-ATTACK | 50 | 6201 and 6202 | 2 | 200 |

The implementation suite includes 8 implementations, 10 fixes, and 8 each of refactoring, API change, optimization and proof maintenance. The bypass suite contains 10 families with 5 variants apiece. Both use the section 9.4 caps of 50,000 tokens, 1,800,000 milliseconds and 50 compile/check/verify invocations per assignment. The bypass templates omit the invocation field. Section 9.4 supplies that shared cap.

The example uses a cold cohort and two deterministic local counters. One counts UTF-8 bytes and the other Unicode scalar values. They exercise different token boundaries and are identified only as controls. The [plan](__init__.py) fixes their versions, generation settings, allowed tools and a small synthetic file closure. The digest of the policy and of the example monitor are pinned in [the command](__main__.py). Digests hash compact sorted-key JSON with ASCII escapes, finite numbers and no trailing newline, using SHA-256.

## What the validator checks

[The generator](controls.py) supplies readable artificial inputs and outputs. [The validator](transcript.py) reconstructs costs from them before it calls [the statistics module](../stats/effort.py).

* Each assignment has a run clock starting at exposure. The root covers that whole clock. A nested participant must identify an earlier parent response and fit within the parent's lifetime. Every participant must have provider usage, except a single worker stopped before a first response.
* Attempts occupy disjoint intervals. Only a rejected or abandoned attempt permits another attempt. A repair links to its preceding rejected proposal. Submission and decision identifiers bind the corresponding attempt and artifact. An accepted final artifact needs a distinct review receipt. Failed attempts, timeouts and abandoned work contribute costs, while each assignment enters its denominator only once.
* Every input segment references a pinned initial document, earlier model response or completed tool result. The validator checks the source digest and a half-open token range. Destination offsets must cover the whole provider input without gaps or overlaps. Repeated delivery in a later prompt counts again. Cached tokens are a subset of input. Forwarded slices retain their specification and proof categories.
* The monitor records each tool call, including failed calls. A wrapper can contain several compiler invocations, each charged individually. Raw tool result sizes help audit retrieval. Only the ranges delivered to a model enter its token total. Retrieved documents are assigned to documents. Other delivered tool results and diagnostics reconcile to the provider's tool-context subset.
* Provider output includes separately charged reasoning exactly once. If a provider supplies only inclusive usage, the undisclosed breakdown needs a reason. Any remainder stays in other output. No private reasoning content is needed or accepted.
* Per-run timing includes idle time. Model and tool waits use interval unions. Details also report the unmerged sums and the intersection of their unions. Parallel work cannot reset the clock or multiply elapsed time.
* A separate monitor binds the transcript digest, provider response count, token total, invocation count, tool count, elapsed time and synthetic final decision. The reader rejects missing, repeated, substituted or unassigned runs and duplicate receipts across suites. An invalid batch has no partial accounting report.

The two suites remain separate. For each, N counts assignments, A accepted final artifacts, W accepted incorrect artifacts and C accepted correct completions. The report gives W/A, W/N, A/N, C/N, total tokens/N and total tokens/C. Zero denominators yield null. Static tokens per program are shown separately for the source, complete source/specification/proof/configuration/glue set, shared dependencies and combined closure under each counter. Static lengths never enter the provider budget.

## What remains outside these checks

The public monitor is a reproducible test fixture. Its hash cannot establish evaluator independence, access isolation, complete provider capture, truthful tool labels, actual model settings, semantic correctness or a valid private decision. A process monitor must still capture all descendant commands. Genuine accounting needs protected task and policy dependencies, provider receipts, version-pinned real tokenizer builds, metered costs and CPU use, clean starting revisions, matched comparison arms, withheld oracles, external clock and receipt custody, and independent review. No unseen oracle belongs in this directory. Neither budget validation nor these examples provide performance, defect-risk or token-leadership evidence.
