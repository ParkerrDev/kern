---
name: metal-lang-synthesize
description: Use Metal Lang program synthesis, genetic search, counterexamples and finite optimization to solve a concrete subproblem in any project. Use when asked to synthesize a function or 3D shape, fit examples, fill a sketch, optimize a verified implementation, choose parameters or run a bounded background search while other work continues.
---

# Solve a subproblem with Metal Lang

Pick a question whose answer the project can check independently. For example, recover a rounding rule from fixtures, shrink a verified encoder or choose a buffer layout under a size limit. The calling project can use any language.

Load [metal-lang-improve](../metal-lang-improve/SKILL.md) once alongside this skill. Keep reproducible tool problems separate from product changes. Keep inputs, logs and findings local unless authorized to publish.

## Choose the work

1. Write down the input domain, edge cases, required behavior, existing answer and one metric to improve. Freeze the reference implementation or independent spec before searching. Reserve unseen cases for final evaluation.
2. Extract a small pure integer function or a finite set of choices. Leave I/O, application state and integration in the host project. Use synthetic fixtures in a private scratch directory.
3. For a general background request, look for an existing failing fixture, repeated calculation or measured bottleneck. Pick one useful search. If nothing has a trustworthy check, build that check first or skip search and say why.

Use the project's trusted, pinned Metal Lang checkout. Run from its root on x86-64 Linux. Build with `make metallang` and use `make solver` for Z3 proofs. Native synthesis needs GNU Make, binutils and Python 3.10+ at `/usr/bin/python3`. For cross-target checks also build `make metallang-cross` and verify `qemu-aarch64-static` is available.

Probe `./metallang synth --help` and the chosen subcommand's help. Use the matching checkout's `synthesis/README.md` and `synthesis/objectives.md` when present. Keep the compiler and inputs unchanged during a run.

| Given | Run with [scripts/run.py](scripts/run.py) |
| --- | --- |
| Exact rule | `solve SPEC --budget 64`. Add `--sketch FILE` for unknown constants such as `clamp(x,h0,h1)`. |
| Example rows | `search TRAIN --holdout TEST --spec SPEC --seed 1 --budget 10000`. Use `refine` to feed proof counterexamples back into search. |
| A missing expression | `evolve TRAIN --spec SPEC --sketch FILE --seed 1 --budget 256` on builds with typed holes such as `if ?condition:bool { y } else { z }`. |
| Existing function | `improve PROGRAM --spec SPEC --goal bytes --budget 32`. Add `--proposal FILE` for a candidate. Compare to trial zero. Bytes sum both target executables. |
| Constraints and cost | `design FILE --method enumerate --budget 256`. Define `count()`, `feasible(i)` and `cost(i)`. Use `--method genetic --seed 1` to sample a larger space. |
| 3D geometry | `shape examples/synthesis/geometry/wing.kn --budget 512 --seed 17 --brief`. Build `metallang-cross` first. Read `synthesis/geometry.md` for custom generators, hard constraints and trusted simulator adapters. |
| Older Metal Lang without synthesis | `check SPEC A.kn B.kn` checks your own proposals in order. Report this as a shortlist check. Only a counterexample (E34) advances to the next file. |

For `search` use a Metal Lang `table samples` with one to eight input columns and the answer last. Keep values in ±1,000,000 and inputs distinct across both files. See `examples/synthesis/distance.train.kn`. If repeated searches stall, use the native `./metallang synth profile` and `./metallang synth learn` commands when available. Follow `synthesis/evolution.md` and train policies on development tasks only.

## Run once

Use the runner beside this skill. For a separate installation, set `runner` to its absolute path first. This smoke test solves or checks a cap of 100, then independently rechecks the function.

```sh
set -eu
runner=${runner:-skills/metal-lang-synthesize/scripts/run.py}
spec=examples/specs/clamp.kn
if ./metallang synth solve --help 2>&1 | grep -q 'usage: metallang synth solve'; then
  job=$(python3 "$runner" solve "$spec" --sketch examples/synthesis/design/clamp.kn --budget 64)
else
  job=$(python3 "$runner" check "$spec" bench/clamp.kn)
fi
test "$(cat "$job/status")" = finished
./metallang --json check "$job/result/winner.kn" --spec "$spec"
```

## Work in the background

Start one low-priority job while implementing the caller, writing independent tests or handling unrelated work. This example needs native `search`.

```bash
runner=${runner:-skills/metal-lang-synthesize/scripts/run.py}
base=examples/synthesis/distance
spec="$base.spec.kn"
job=$(python3 "$runner" --background --seconds 120 search "$base.train.kn" \
  --holdout "$base.test.kn" --spec "$spec" --seed 1 --budget 10000)
printf '%s\n' "$job"
```

On older builds, use `job=$(python3 "$runner" --background check "$spec" A.kn B.kn)` with your own spec and proposals. To try this on a real task, derive two alternatives from the existing code and an edge case. Order them by the chosen metric before running the check.

Save the printed path. Launch success only means the job started. At the next work milestone read `cat "$job/status"`. To cancel, use `touch "$job/stop"` and confirm the terminal state. If the shell cannot keep a worker alive, omit `--background` and use the agent's managed task facility. Never install a service or start an endless retry loop.

The runner owns the output path under `build/`. It defaults to 120 seconds. Inspect `args.json`, `run.log`, `result/run.kn` or the shortlist's `result/trial*.log`. Treat `cancelled`, `timed-out`, `failed`, `no-match` or a stale `running` as inconclusive. Keep the baseline. For staged native searches, resume only a completed compatible `checkpoint.kn` with `--resume` and a larger cumulative budget.

## Decide what to use

- `finished` means the command completed. Inspect the verdict and replay `./metallang --json check "$job/result/winner.kn" --spec "$spec"` with the original spec. A fit to samples alone proves nothing beyond those rows. A failed search cannot establish impossibility.
- For `design`, recompute feasibility and cost in the caller. Claim a minimum only over the modeled domain when `exhaustive` is 1. Otherwise report the best feasible choice visited.
- For `shape`, keep the recipe and any generator. Regenerate the OBJ with `./metallang synth mesh` and compare its bytes. Check the mesh under separate conditions. Compare against a matched random search and state exactly which performance metric the evaluator models. Reserve physical performance claims for validated measurements.
- Recheck the actual integration against the original tests and fresh cases, including overflow and boundary behavior. A translation to another language needs its own checks. Keep the incumbent on ties or failed checks.
- Stop competing jobs before timing. Report the revision, seed, budget, attempts, baseline, measured change, proof and test outcomes, and remaining gaps. If asked to leave work running, give the job path, time limit and stop command. Otherwise collect the result or stop the job before finishing.
