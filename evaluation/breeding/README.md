# How Metal Lang can learn to write better programs

For the integrated commands and a separate comparison on new tasks, see [what Metal Lang learned to synthesize](transfer.md).

Start with the value a program must return. Mutate one of the expressions it actually uses. Let the verifier decide which arithmetic is safe. Optimize the cost of getting a proved solution, including failed searches.

This directory contains an offline experiment. It builds variants of the [Metal Lang engine](../../synthesis/engine.kn) in a fresh directory. It leaves the compiler, KGP1 encoding, shipping search defaults and checkpoints alone.

## Profile a function or try the solver

Use the checkout's Linux x86-64 compiler, Python 3.11 or newer and solver. Each command takes a fresh output path.

```sh
make metallang solver
python3 -m evaluation.breeding.profile examples/synthesis/distance.train.kn -o build/current.kn
python3 -m evaluation.breeding.profile examples/synthesis/distance.train.kn --policy 1 -o build/live.kn
python3 -m evaluation.breeding.solve examples/synthesis/distance.train.kn \
  --holdout examples/synthesis/distance.test.kn \
  --spec examples/synthesis/distance.spec.kn -o build/proved
build/proved/winner -8 5
```

Replace the three inputs with your own [Metal Lang examples and exact spec](../../synthesis/README.md). The profiler accepts a seed and budget, uses absolute loss and 12 instructions, and limits the event stream to roughly 64 MB and 100,000 proposals. It makes two searches and compares the full archives. Its token list is diagnostic. It does not certify a program.

The solver defaults to policy 1, a 10,000 proposal cap and one proof checkpoint at the first zero loss. Pass `--full` to spend the whole budget before proving. If the original candidate fails with E34, it can try one change to arithmetic semantics. If that also fails, it resumes once up to the cap. A timeout or unresolved obligation stops publication. It verifies a new build and replays every supplied example. Only accepted runs publish source and executable. In the report, proof mode 1 means direct and 2 means widened. Mode 0 means no proof. A repaired source cannot generally round trip through KGP1. Keep that source.

## Where the budget goes

The main experiment used 11,520,000 proposals across 1,152 searches. The baseline portion of the transfer test had 192 searches and 1,920,000 proposals. Each proposal belongs to one row below, with history reset at the beginning of every search.

| Outcome | Current engine | Live insertion |
| --- | ---: | ---: |
| Matches current cell, scoring skipped | 290,216 | 198,338 |
| Already scored this exact program, scored again | 330,189 | 319,199 |
| New program, same answers on all training rows | 872,843 | 899,326 |
| First occurrence of this answer vector | 426,752 | 503,137 |

The two middle rows used real evaluation work. Different expressions that agree on examples can diverge at a boundary, satisfy different laws or support different descendants. Only byte-identical code under an identical evaluation protocol is immediately safe to reuse for scoring. A vector match is evidence for diversity management. A score match is weaker still.

Archive admission answers a different question. The baseline skipped 15.1%, scored worse than the cell on 61.6%, tied it on 15.9% and filled or improved it on 7.3%. It took the global lead 3,482 times, including the initial identity in each search. These are decisions inside the optimizer. Compilation and the independent verifier run later.

The [trace](../../synthesis/trace.kn) captures one event after simplification per proposal. [Analysis](../../synthesis/telemetry.py) uses exact token bytes and complete ordered prediction vectors, without a lossy hash. The report fields are counts. `raw` and `dead` count instructions before and removed by the backward pass. `trimmed` counts proposals shortened. `zero` counts scored zero-loss proposals. `first_fit` is zero on failure. The progress table includes powers of two, first fit and the final attempt.

Operation IDs in order from 0 through 10 are initial, fresh, crossover, extend, insert, delete, edit, three mutations, wrap, branch and backward. A failed crossover that falls back to mutation gets the actual mutation label. The three-mutation category receives one combined outcome. `fill` is an empty cell, `replace` beats its incumbent, and `lead` can overlap either. The identities below hold per operation.

```text
attempts = skip + worse + tie + replace + fill
attempts = skip + repeat + alias + novel
```

## Which mutations helped

The [Metal Lang operators](../../synthesis/variation.kn) can be enabled independently. Add the numbers to combine them.

| Policy bit | How it forms an expression | Exact training fits when used alone, out of 72 |
| --- | --- | ---: |
| 0 | Present engine | 63 |
| 1 | Choose a live operand or the return. Read its register and write the transformed value back there | 70 |
| 2 | Sometimes add a comparison and its consuming selection together | 62 |
| 4 | Build fresh instruction chains backwards from the return | 59 |

A backward chain guarantees a path to the output. It still lost four development fits. This is why I would never reward a policy solely for removing dead code. The eight combinations in order from 0 through 7 fit 63, 70, 62, 67, 59, 66, 64 and 66 trials. The median task accounted for seven extra fits under policy 1. Affine lost one and conditional gained one.

A [Metal Lang selector](choose.kn) picked the most training fits, then the smallest total first-fit cost, charging 10,001 for misses, then the smallest policy number. Python checked its answer independently. Selection used six development tasks and seeds 101 through 112. The policy was fixed before running the six tasks below with seeds 2001 through 2032. Policy 8 is the existing random control. Each method ran all 10,000 attempts, including the identity. The training grid was the Cartesian product of -5, -2, 0, 1, 4. The test grid used -13, -1, 2, 7.

| Transfer task, 32 seeds each | Current fits both grids | Live fits both grids | Live proved directly | Live proved after one optional repair |
| --- | ---: | ---: | ---: | ---: |
| Squared distance | 32 | 32 | 32 | 32 |
| Multiply and add | 32 | 32 | 0 | 32 |
| Quadratic | 28 | 29 | 0 | 29 |
| Choose by sign | 25 | 25 | 22 | 25 |
| Range of three numbers | 0 | 4 | 4 | 4 |
| Sum of magnitudes | 29 | 31 | 29 | 31 |
| Total | 146 | 153 | 87 | 153 |

The baseline proved 78 directly and 146 with the same repair. Random search proved 35 and 52. Training alone gave 149, 159 and 52 fits for baseline, live and random respectively. Six live fits failed on new inputs. The three-number range still failed on 28 of 32 live runs.

Among standalone insertion proposals, simplification shortened 124,496 of 214,193 baseline inserts and zero of 212,866 live inserts. The share producing fresh behavior went from 19.7% to 38.4%. Variation of other operations and parent selection also changes the search path. These counts cannot assign all later credit to one edit.

## The most useful language change was arithmetic

For inputs 1,000,000, 1,000,000 and -1,000,000, the two expressions below produce 0 and 1,000,000. The spec requires the latter.

```metallang
clamp(clamp(x*y,-1000000,1000000)+z,-1000000,1000000)
clamp(x*y+z,-1000000,1000000)
```

The existing genome clamps every arithmetic operation. Its short multiply-add program therefore cannot express the second meaning in two ordinary arithmetic instructions. Searching longer for the same two-instruction shape cannot fix that. Metal Lang source already supports checked intermediates.

After inspecting the counterexamples I added a [second search over arithmetic semantics](repair.py). For a program rejected by the spec, try omitting saturation on intermediate add, subtract, multiply and square nodes. Preserve the final operator and input guard. Treat the result as a different program. Compile it against the unchanged spec and reject possible signed overflow. A negative test exercises three consecutive squares.

All 151 E34 failures across the three methods passed after this change, covering 117 distinct programs. This was a retrospective experiment. It covers only finalists that already matched both grids. It does not recover the programs that missed examples, and the tests are related.

## Fresh confirmation and time

I then froze the repair and compared full search against pausing at the first training fit. Both paths had the same proof and repair opportunities. Four new tasks used seeds 4001 through 4016. They were product minus a third input, twice one input plus another, magnitude of a sum and a bounded maximum. Every successful binary also ran on all combinations of -1,000,000, 0 and 1,000,000. These tasks deliberately exercise arithmetic boundaries. They are not a broad sample of software.

| Live insertion, 64 runs | Full search | Early proof |
| --- | ---: | ---: |
| Proved directly | 38 | 37 |
| Additional proofs after widening | 26 | 27 |
| Total proposals | 640,000 | 136,897 |
| Proof attempts | 90 | 104 |
| Resumptions | 0 | 7 |
| Mean original instructions | 2.03 | 2.91 |
| Search and proof, first run | 2.474 s | 2.147 s |
| Search and proof, repeat | 2.136 s | 1.955 s |

Both repetitions gave identical non-timing outcomes. With baseline mutation and the same proof options, 63 of 64 passed under either stopping rule. The faster stopping policy gives up time to shorten the solution. Use it when a correct program is the priority. Keep a separate minimization pass for size.

Full-budget live insertion cost 8.0% more search time on transfer, with a descriptive 95% seed bootstrap range of 4.8% to 11.5% more. The [partial loss cutoff](../../synthesis/cut.kn) preserved every archive byte but showed no reliable time saving. Its baseline time ratio was 1.017 with a range of 0.979 to 1.059. It only saves loss accumulation after the columns have been evaluated. The checked law proves the nonnegative remainder inequality. It does not verify the whole task runtime.

For live insertion on the fresh tasks, early proof divided by full time was 0.868 (0.758 to 1.037) and 0.915 (0.762 to 1.116). These ranges include 1. The transfer difference in direct proof rates was +4.69 percentage points (0.00 to +9.38). With repair it was +3.65 points (-1.56 to +8.85). Keep live insertion experimental. The clearest gain is recovering valid programs by changing arithmetic semantics.

## How I would change Metal Lang

1. **Expose typed holes in pure expressions.** A hole carries a result type, known range, effects, available operands and outstanding proof obligations. Pick an edge that feeds the result. Only admit replacements whose output and preconditions fit that edge. Rebuild one expression and its dependents. Keep the spec, holdout, verifier and effect boundary outside the mutable region. A small syntax experiment could allow `?value` inside a pure function with an external spec. This is a proposal.
2. **Make arithmetic semantics explicit in the representation.** Give checked arithmetic and saturating arithmetic different nodes. Track a conservative range at each node. Try the checked form when representable. Use an explicit clamp when the contract requires it. A failed range proof can trigger a wider representation or a different expression. Never assume saturating addition is associative.
3. **Generate the search grammar from one operation declaration.** Store argument and result types, arity, range transfer, purity, evaluator, renderer and proven rewrite laws together. Derive the decoder and legal mutations from it. Use a typed expression graph with shared values while searching. Allocate registers when lowering. This avoids changing unrelated consumers of a reused register. Keep KGP1 as an interchange option for its supported subset.
4. **Reuse work at the right level.** Cache exact program scores by canonical code, semantics, inputs and loss. Canonicalize operand order only for operations with a checked commutativity law. Cache pure subexpressions by dependency. For equal sample vectors keep structurally different representatives. Ask the verifier for a distinguishing input before discarding one permanently. The next experiment should measure time and memory per cache hit.
5. **Turn counterexamples into new development constraints.** Preserve the original input and failing candidate, derive the expected result from an independent oracle, append that input to training and rescore the entire archive under a new dataset digest. Keep held-out examples sealed. If an exact output cannot be derived, retain the failed obligation and request a different candidate. The prototype presently tries one arithmetic repair and resumes. It does not train on counterexamples.
6. **Let the optimizer tune a bounded policy.** Compare candidates on matched tasks and seeds. Log attempted edits, new behaviors, time, parent lineage, failures and descendant contributions. Give a minimum exploration budget to infrequent operators. Tune on training tasks only, then freeze. Rank by proved completions, total cost including failures, and program size. Keep changes on a trial basis until fresh task families show repeatable gains without new wrong acceptances. The current tournament enumerates eight choices. It cannot rewrite the compiler or its judge.

For prior work, see [strongly typed genetic programming](https://davidmontana.net/papers/stgp.pdf), [observational equivalence in program synthesis](https://people.csail.mit.edu/asolar/SynthesisCourse/Lecture3.htm) and [adaptive operator selection](https://ml.informatik.uni-freiburg.de/wp-content/uploads/papers/09-SLS-DS-Proceedings-IridiaTR.pdf#page=19).

## Reproduce the study

```sh
make metallang metallang-cross solver
python3 -B -m unittest evaluation.breeding.test_breeding
python3 -m evaluation.observe run -o build/study.host.json -- taskset -c 10 python3 -m evaluation.breeding.study -o build/trial
python3 -m evaluation.breeding.repair build/trial -o build/repair
python3 -m evaluation.observe run -o build/confirm.host.json -- taskset -c 10 python3 -m evaluation.breeding.confirm -o build/confirm
python3 -m evaluation.observe run -o build/repeat.host.json -- taskset -c 10 python3 -m evaluation.breeding.confirm -o build/repeat
python3 -m evaluation.breeding.summary build/trial build/repair build/confirm build/repeat -o build/summary.kn
```

Use an allowed CPU. The tests require qemu-aarch64-static. The measurements used a separate source snapshot of b0803c14800caba0d6b2d3fab34362f8dcae61f8 on a Core i9-14900HX, CPU 10, nice 10. The engine was built with `--io --opt`. Plain, instrumented and cutoff runs had identical final reports in each trial. Only uninstrumented runs count for timing. The transfer clock covers process startup, search, input and archive output. Confirmation adds candidate generation, proofs, builds and retries. Both exclude engine compilation, data preparation, final native test replay and host monitoring setup. No runs were dropped. The observer flagged CPU pressure and an increased throttle counter in all three captures. Energy was unavailable. Keep the host traces private.

[Summary](summary.py) uses 10,000 paired bootstrap draws of seed columns, keeping tasks fixed. Intervals describe this suite and seed variation only. Repeats use the same seeds. They do not increase the sample size. The engine, codec, compiler, solver and hardware remain trusted. This is local development evidence.

The per-task tables store runs, operations and progress. Original archive replies use the engine's text protocol. In the proof columns 1 means proved, 0 means a counterexample, -1 means unattempted, -2 another failure, -3 timeout and -4 a rejected widening overflow. In the confirmation table use the direct and wide columns separately. The output folder must be new for each run.
