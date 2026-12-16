# What Metal Lang learned to synthesize

On eight new integer functions, the learned strategy produced a proved program in **63 of 96 searches**. The original engine succeeded in 9. The two methods used the same upper limit of 256 proposals per search. The learned strategy solved seven functions at least once, missed one entirely and took longer in aggregate. [Try the commands and typed sketches](../../synthesis/evolution.md).

## How the comparison works

The [training set](../../examples/synthesis/evolve/development) contains five tasks. Metal Lang tried eight strategies on each task with seeds 581 through 583. A [Metal Lang selector and an independent implementation](../../synthesis/learn.py) ranked them by proved outcomes, then attempts with failures charged the full limit, then graph size and strategy number. Four strategies proved all 15 cases. Policy 5 used 1,235 attempts, the fewest among those four. The [120 training runs](evidence/training.kn) together cost 19,443 proposals and 5.441 seconds.

The [experiment](accept.py) froze the policy before running the transfer functions. It checked the policy bytes before every run and fingerprinted the compiler, search code, experiment and development inputs. Each task used 12 new seeds, 7201 through 7212. Order within each task and seed was randomized. KGP1 always consumes the full budget. Both graph strategies stop at the first proof by default. Equal caps allow different amounts of work. A graph edit and a KGP1 edit can also have different costs.

| Method in the [288 trial records](evidence/transfer.kn) | Proved / 96 | Proposals | Scored | CLI seconds | Seconds per proof |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0. KGP1 search | 9 | 24,576 | 19,610 | 14.736 | 1.637 |
| 1. Graph, policy 0 | 8 | 23,782 | 15,809 | 12.086 | 1.511 |
| 2. Graph, policy 5 | 63 | 14,295 | 12,211 | 16.894 | 0.268 |

The acceptance rule required at least as many proved outcomes as **each** control with fewer total proposals or fewer scores. The learned strategy saved 41.8% of proposals and 37.7% of scores relative to KGP1. Charging the entire training tournament to this batch brings its totals to 33,738 proposals and 22.335 seconds, or 0.355 seconds per proof. The proposal saving applies when reusing the frozen policy.

Times sum whole CLI calls including failures, startup, proof, reporting and replay inside the command. The later independent audit is excluded. Relative to KGP1, the learned batch took 14.6% longer even before training. The machine was an Intel Core i9-14900HX running Linux on logical CPU 10 at nice 10. The observer sampled the fresh run 55 times and flagged CPU pressure and throttling. Energy was unavailable. Times are descriptive. No energy, compiler speed or agent token savings follow from these measurements.

[Paired resampling](summary.py) drew 10,000 samples of the 12 seed columns, keeping tasks and methods together. The middle 95% ranged from 50.00 to 63.54 percentage points of additional proofs versus KGP1, with an observed gain of 56.25 points. The proposal ratio ranged from 0.566 to 0.596 and the scored ratio from 0.604 to 0.641. These describe variability across seeds on eight fixed, related tasks. They say little about other kinds of programs.

## Which functions benefited

Each entry counts successful seeds out of 12. The formulas below omit the common output clamp to ±1,000,000. Any input outside that interval requires zero. Every method receives the same independently written exact specification and the same example tables. Training uses the Cartesian product of {-4, -1, 2, 5}. The held-out grid uses {-11, 3, 8}.

| Task in file order | KGP1 | Graph 0 | Graph 5 |
| --- | ---: | ---: | ---: |
| `(x+y)*z` | 1 | 0 | 12 |
| `min(x+y,z)` | 0 | 0 | 12 |
| `x*x-y` | 0 | 1 | 12 |
| `-(x*y)` | 2 | 0 | 0 |
| `abs(min(x,y))` | 1 | 6 | 12 |
| `max(x-y,z)` | 2 | 0 | 12 |
| `(x-y)*(x-y)` | 3 | 1 | 2 |
| `abs(x*y-z)` | 0 | 0 | 1 |

## What consumed the search budget

The learned strategy enumerates small typed expressions, seeds affine candidates where possible and prefers checked intermediate results with saturation at the end. It leaves recent-reward weighting off. [Operator records](evidence/effort.kn) show where this helps.

| Graph proposals | Control | Learned |
| --- | ---: | ---: |
| Invalid | 110 | 430 |
| Exact duplicates skipped | 7,863 | 1,654 |
| Scored with a previously seen output vector | 8,126 | 3,024 |
| Scored with a new output vector | 7,683 | 9,187 |

The four rows partition all graph attempts. Novelty counts restart on counterexamples. Identical sample outputs can conceal different behavior on unsampled inputs, so only structural duplicates skip scoring. The learned strategy served 27,204 complete column cache hits and materialized 993,936 scalar values. It checked 183 subgraph obligations and encountered no proof counterexamples on these transfer trials.

Enumeration supplied the final proposal for 60 proofs, crossover for two and wrapping for one. Of 845 arithmetic edits, 746 repeated a known graph and only four yielded new sample behavior. That makes arithmetic edits a good target for avoiding no-op changes. A winner's last edit cannot measure the contribution of all its ancestors. These numbers give much stronger evidence for the typed enumeration order than for genetic crossover alone.

## Which policy settings mattered

A [follow-up experiment](ablate.py) flipped one setting at a time on the same 96 task and seed pairs. The [288 follow-up runs](evidence/ablation.kn) did not affect selection. Every success had to pass the same spec and native reference checks, plus four more inputs on x86-64 and emulated AArch64.

| Setting relative to policy 5 | Proved | Proposals | Scored | Counterexamples |
| --- | ---: | ---: | ---: | ---: |
| Frozen policy 5 | 63 | 14,295 | 12,211 | 0 |
| Disable enumeration and affine seeding, policy 4 | 7 | 24,029 | 15,944 | 0 |
| Enable recent-reward weighting, policy 7 | 60 | 14,643 | 13,445 | 1 |
| Saturate intermediate arithmetic, policy 1 | 63 | 14,427 | 12,271 | 12 |

All transfer tasks have at least two inputs, so the one-input affine shortcut never applies. Removing enumeration lost 56 proofs and gained none. Weighting recent rewards lost three. Saturating intermediate results gained three and lost three, with 12 counterexamples. The simple enumerating strategy tied the learned proof count and cost only 132 more attempts. Evidence for the value of systematic enumeration is strong on this suite. The extra benefit of tuning beyond that is small.

## When a proof changes the search

In development, policy 1 on `product_plus` at seed 582 produced a perfect sample fit at attempt 149. Metal Lang refuted it on (1,000,000, 1,000,000, -1,000,000). Clamping the product too early returned zero. The external rule required 1,000,000. The engine added that row, rescored 26 archive cells, reused one subgraph obligation and passed the full proof on attempt 150. [The regression test](../../tests/evolution.py) also rejects conflicting hole types, false laws, altered fragments, ambiguous specifications and held-out data leaks.

The [earlier campaign](evidence/first.kn) used different functions and seeds 6101 through 6112. It yielded 75 proofs for the frozen policy versus 9 and 10 for the controls. All 12 attempts at `(x-y)*z` failed under an overly narrow operand constraint. The [revised range analysis](../../synthesis/graph.py) bounds the product interval and generates a checked law for the evaluator. Replaying seed 6101 then proved it on proposal 131. This informed development, so the headline comparison uses fresh functions and seeds.

After scoring, supplying a [negation sketch](../../examples/synthesis/evolve/negative_product.kn) solved the missed product in 11 proposals at seed 7201. A [shared hole](../../examples/synthesis/evolve/square_gap.kn) solved the squared gap in 10. Proving a clamped `x*y-z` fragment cost 151 proposals. Reusing it inside a [magnitude sketch](../../examples/synthesis/evolve/magnitude.kn) solved the last task in four more. These guided results are excluded from the automatic comparison.

## Reproduce and challenge the results

Use a Linux x86-64 checkout with Python 3.11 or later, the solver and `qemu-aarch64-static`. Use new output paths.

```sh
make metallang metallang-cross solver
make synth-test
make -f packaging/Makefile test
python3 -B -m evaluation.breeding.accept --fresh -o build/transfer
python3 -B -m evaluation.breeding.audit build/transfer -o build/effort.kn
python3 -B -m evaluation.breeding.ablate build/transfer -o build/ablation
```

The experiment rebuilds each winner from source against the external specification, compares its bytes and checks a Python reference on all combinations of {-1,000,000, 0, 1,000,000} and both signed 64-bit extremes. The [auditor](audit.py) reconstructs the tournament, rechecks the development winners and verifies transfer coverage, counters, ancestry order and graph emission. It recompiles every accepted transfer program with the external specification for native x86-64 and emulated AArch64. It checks an additional 12 seeded random inputs and two out-of-range cases on each architecture per winner. The fresh campaign passed all 1,120 extra cases per architecture for 80 winners. The first campaign passed all 1,316 per architecture for 94 winners. No disagreement was observed.

To check only the aggregate inequalities in the saved results, append [the audit laws](audit.kn). This is a smaller check than reproducing and replaying each trial.

```sh
cat evaluation/breeding/evidence/transfer.kn evaluation/breeding/audit.kn > build/verified-transfer.kn
./metallang build build/verified-transfer.kn -o build/verified-transfer
build/verified-transfer
```

This prints 63. Changing the learned count from 63 to 7 in a temporary copy caused E34. Neither the learned policy nor its score changes ordinary builds, verification rules or the default search.
