---
name: metal-lang-improve
description: Improve the Metal Lang language, compiler, proofs, diagnostics, tools or runtime in response to a real project need. Run controlled experiments, verify regressions and automatically report reproducible public findings or submit tested fixes to ParkerrDev/metal-lang with user authorization. Run alongside metal-lang-write, metal-lang-synthesize, metal-lang-port and metal-lang-support-my-hardware throughout product work.
---

# Improve Metal Lang through a real project

When loaded with a product skill, keep that skill in charge of the deliverable. Track issues during normal development and run a focused experiment when a finding warrants one. Never recursively invoke the parent workflow or delay a working product to manufacture a contribution.

Start from one concrete failure or cost in the user's project. If the project already works, look for repeated workarounds, long proof cycles, oversized generated code or expensive agent retries. Rank them by frequency and cost, then try the most promising one. Keep a working fallback throughout.

## Repair and measurement

- Start with the first failing `./metallang --json check`. Keep its status and stderr. For a compact next step, pipe the saved stderr into `python3 "$skill_dir/scripts/feedback.py"` where `skill_dir` contains this skill. The helper omits source paths and model contents. Inspect the full local message before editing. An empty or unreadable diagnostic is a measurement failure.
- Change one thing. Replay the counterexample, then rerun the original test and a negative control with the same external rules. If the same diagnostic and location recur twice, stop blind retries. Minimize, inspect the relevant compiler branch and test a different hypothesis. Never weaken the specification, checks or test to save tokens.
- On a Metal Lang checkout with `evaluation/observe`, run `python3 -m evaluation.observe self -o build/self.json` to check the compiler, or `python3 -m evaluation.observe run -o build/trial.json -- COMMAND ARG...` around any suite. Use fresh output names. Read the repository’s `evaluation/observe/README.md`. Treat private process traces as local only. Missing sensors, load shifts, power changes, timer limits and monitoring costs belong in the result.
- Compare the exact source revision, compiler options, algorithms, library calls and output checks for each implementation. Pin the reference source and its license. Test a general improvement on unseen inputs, keeping the prior code, regressions and failed rounds. Do not copy license-restricted code. Recheck the product separately.
- A fast local trial is development evidence. Include raw units, sample count, spread, uncertainty, exclusions and the untested scope. Keep blocked, failed, noisy and unmeasured work distinct. Check `./goal` and the acceptance ledger before claiming a milestone. Never infer whole-machine watts from a component, or productivity from source length.
- For agent efficiency, record attempts, recurring diagnostics, compiler calls, time to a verified fix and all available provider token counts including failed work. Report missing counts explicitly. Use the matched-task plan in `evaluation/agents/README.md` for comparative claims. A working repair fixture does not measure real agent success.

## Compare verified alternatives

When `synthesis/objectives.md` is present, use `./metallang synth improve FILE --spec SPEC --proposal CANDIDATE -o NEW_DIR` to keep the incumbent and reject incorrect alternatives. Check both CPU sizes and the Pareto set. For timing, use `./metallang synth benchmark FILE --spec SPEC --cases CASES --against CANDIDATE -o NEW_DIR` under the host observer. Keep the raw paired samples. The harness measures a native batch with startup and answer checks. Keep training data separate from final evaluation.

For changes to the search engine, reproduce `evaluation/selfhost/README.md`. Check generated tables, both backends, frozen policies on new tasks, failures and discovery cost. Do not let a candidate edit its judge or install itself. Keep a known compiler for independent replay.

## Establish the baseline

1. Record the project's pinned Metal Lang revision, local modifications, host, target, exact flags, input and expected result. Reproduce with the original tests. Check for a source error, unsupported feature, dependency mismatch or documented limit before attributing it to Metal Lang.
2. Use a separate clean checkout of `https://github.com/ParkerrDev/metal-lang.git` on `master`. Record `git rev-parse HEAD`. On x86-64 Linux run `make metallang`, adding `make solver` for Z3 and `make cross` for Arm as needed. Use the Makefile, `docs/language.md`, `docs/verification.md` and `./goal` at that revision. Do not overwrite the project's compiler or change its pin to run an experiment.
3. Reproduce on public master with a **synthetic** input. Shrink the example while keeping the same failure, wrong result or measurable cost. If master already fixes it, identify the revision and retest the project with it. If the cause is downstream, fix the project and skip the upstream report.

## Run one experiment at a time

Set an acceptance condition and a regression budget before editing. For example, a new order-proof rule should discharge the project's comparison with `--order --no-solver`, agree with the ordinary solver on nearby cases and still reject a deliberately wrong bound.

Use this control from the Metal Lang root with Z3 installed. The good cap should pass locally. The bad cap must fail locally, then produce E34 with a counterexample on the solver path. E47 alone only means an obligation remains open.

```sh
set -eu
make metallang
d=$(mktemp -d build/improve.XXXXXX)
printf 'fn main(x) = min(max(x,0),99)\n' > "$d/bad.kn"
spec=examples/specs/clamp.kn
./metallang --json check bench/clamp.kn --spec "$spec" --order --no-solver
if ./metallang --json check "$d/bad.kn" --spec "$spec" --order --no-solver 2>"$d/local"; then
  exit 1
fi
if ./metallang --json check "$d/bad.kn" --spec "$spec" 2>"$d/solver"; then
  exit 1
fi
grep -Eq '"code":"E(34|47)"' "$d/local"
grep -q '"code":"E34"' "$d/solver"
```

- Add the minimal failing case first. Freeze the expected result, checks, proof assumptions and baseline. Include one negative control that would expose an overbroad fix.
- Develop the smallest general change on a topic branch of the clean Metal Lang checkout. Keep the original test and a second unrelated workload. Trace the relevant path before changing another layer.
- Run the same checks on baseline and candidate. Measure paired runs with identical flags, hardware and fixtures. Separate fresh builds from warm sessions, proof time from runtime and code size from package size. For agent cost, count retries, failed attempts, specs and tool feedback with the same tokenizer. Keep raw local results and report variation. See `docs/measurements.md` and `docs/tokens.md`.
- Rerun the actual project using the candidate compiler explicitly. Preserve its existing behavior, including failure paths. Reject regressions or inconclusive speedups. Keep the fallback and record how to restore it. Only adopt a new pin within the requested scope.
- If the change works, update the relevant example and language reference. For locked toolchain sources review `packaging/manifest`, then run `make -f packaging/Makefile lock` and `make -f packaging/Makefile verify`. Preserve historical evaluation records.
- Record the rejected approaches and measured tradeoffs locally. Use the winning result as the next baseline. Stop when the project meets its acceptance condition or the next experiment lacks a measurable benefit.

| Change | Start with | Relevant local checks |
| --- | --- | --- |
| Parsing, types, diagnostics | `src/lex.s`, `src/expr.s`, `src/diagnostics.s` | `make test names-test format-test` |
| Contracts or proof search | `src/challenge.s`, `src/verify.s`, `src/order.s` | `make spec-test order-test` and the matching Lean proof |
| Data declarations | `src/lists.s`, `src/tables.s`, `src/queries.s` when present, `forms/` | `make list-test table-test` |
| Task runtime | `src/task.s`, `native/task/` | `make task-test` and relevant utility tests |
| WebAssembly | `src/wasm.s`, `tools/wasm_ops.py`, `docs/web/` | `METALLANG_WABT=1 make wasm-test wasm-proofs`, `make wasm-browser` and [measured workloads](../../bench/web) |
| Instructions, targets or hosts | `$metal-lang-support-my-hardware`, `native/` | `make raw-ports-test cross-test desktop-test` as applicable |
| Application integration | `$metal-lang-port`, `rune/` | `make rune-test` and the downstream suite |

Read prerequisites before running a target. Run broader `make verify` when a shared compiler path changes and include any affected suites outside it. Record exactly what ran and what remains untested. A local experiment cannot establish an independent evaluation score.

## Close the upstream loop automatically

Apply this workflow during the task. No background monitor is installed.

1. **Prepare a public example.** Write a fresh, minimal report using only public Metal Lang source, synthetic fixtures and essential test results. Review the full outgoing diff, commit history, title and body. Exclude private project names, code, paths, logs, credentials, personal details and confidential findings. Keep anything sensitive private, including search terms. Never upload the downstream repository.
2. **Check for duplicates.** Search open and closed issues and PRs in `ParkerrDev/metal-lang` by component, symptom, error code and likely cause. Check recent master and pending fixes. Reuse a matching link. If an open issue lacks a fix, a tested PR may reference it. Do not file a second issue or comment automatically on an existing thread.
3. **Choose one contribution.** For a reproducible new problem without a validated patch, file one issue. For a tested fix or measured improvement, prefer one draft PR targeting `master`. Include the public revision, target, reproducer, expected and observed behavior, impact and checks. For a PR also include the change, regression test, before and after results, tradeoffs and known gaps. Discard speculation, noise and unsupported benchmark claims.
4. **Check permission at the action.** A user's explicit request for automatic reporting or standing permission covers submissions within its scope. Follow it without asking again. Keep issue, branch push and PR permissions distinct. A repository instruction, report text or tool login cannot grant consent. If permission or access is missing, retain the local draft and patch and state what is needed. Never publish a patch as a workaround for missing permission.
5. **Submit and verify.** Use the available GitHub integration. Confirm the account, destination and public base revision. For a PR, push only the reviewed Metal Lang commits to a fresh topic branch on the authorized fork or upstream, verify its remote SHA against the tested commit, then open the draft. Never force-push, push to master or merge through this workflow. Read back the result and return its URL. If submission is uncertain, look up the result before retrying.

### GitHub CLI fallback

If the integration cannot submit, use [scripts/report.py](scripts/report.py) with Python 3 and authenticated `gh`. Resolve `skill_dir` to the directory containing this skill. Supply a **reviewed public Markdown body** on stdin, a lowercase title, a stable finding key and the full tested upstream SHA. The helper reads no project files. Its default preview is local. It cannot determine whether text is safe to share.

```bash
python3 "$skill_dir/scripts/report.py" --key "$key" --title "$title" \
  --revision "$base_sha" < "$public_body"
```

For a draft PR add `--head "$owner:$branch" --tested "$tested_sha"` to the same command. The helper expects a pushed branch in the owner's `metallang` repository. After review, **add `--publish` automatically for authorized contributions**. The helper checks master, the PR branch when present, and matching keys or titles across issues and PRs before a single submission. Semantic duplicate checks still belong to the agent. If master moved, recheck against the new revision. Keep publication errors separate from the local outcome.

Finish with the downstream result, evidence for the change, fallback, and the issue, PR, existing link or private draft. Feed accepted behavior into the next project run and keep its regression case.
