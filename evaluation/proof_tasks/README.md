# Additional proof controls

These are proposed exact statements and constructive Lean 4 reference proofs for BS-PROOF-0025 through BS-PROOF-0048. The supplied catalog specifies topics for this half of the suite. [Tasks.lean](Tasks.lean) gives each topic a concrete meaning. [Reference.lean](Reference.lean) proves those propositions. The 24 named language and utility laws in the first half of the suite have separate evidence requirements.

Run these commands at the repository root using Python 3.10 or later and the official Lean 4.34.0 distribution with `leanchecker` beside `lean`.

```sh
python3 -m evaluation.proof_tasks --all --manifest-only
python3 -m evaluation.proof_tasks --task PT-011
python3 -m evaluation.proof_tasks --all
python3 -m evaluation.proof_tasks --all --isolated
python3 -m unittest discover -s evaluation/proof_tasks -v
```

The manifest command needs only Python. It emits one JSON line per case, including the exact statement, source digests and supporting declarations. The batch command checks both complete modules. The isolated command rebuilds each proof with its listed helpers in a new directory. PT-003 includes PT-001 and PT-010 includes PT-009. The extracted source digest includes all these local dependencies.

## Addition in three languages

[Four Metal Lang proofs](../../examples/induction.kn) · [Lean statements](Tasks.lean) · [Lean proofs](Reference.lean) · [Bend source](Addition.bend) · [Samples](../../bench/proof-addition.json) · [Medians](../../docs/proof-addition.csv)

All three files define addition by recursion on the first argument. They prove right identity, associativity and commutativity for all natural numbers (PT-001 through PT-003). A fourth law moves a successor on the right outside the sum. It supplies the induction step for commutativity. Metal Lang checks both cases of each induction without Z3.

The [translator](naturals.py) parses the Metal Lang source separately, reconstructs induction and rewriting in Lean, and bounds the number of rewrite steps. The [bridge](AdditionBridge.lean.inc) proves that the translated definition agrees with the pinned definition on every pair of inputs. It applies the translated laws at the three exact catalog types. Lean checks all nine declarations without axiom dependencies and `leanchecker` replays both modules. [Tests](test_addition.py) include true but weakened statements so that a successful proof of a different law cannot satisfy the check. This validates these particular propositions. The general soundness of the assembly checker and its connection to executable arithmetic remain open. The Bend statements were compared by hand.

A [separate Lean model](../../proofs/Induction.lean) proves the abstract induction and rewrite rules under [explicit interpretation assumptions](../../docs/verification.md#why-the-induction-rule-works). It also checks the right identity example with symbolic terms. The model tests run in the proof suite, outside the timed comparison.

### Reproduce the checks

Build Metal Lang locally. Use the Lean distribution above for the separate replay. Collecting new timings also requires Bend 2.0.40, a C compiler called `cc` and the comparison environment with `tiktoken` 0.14.0. Use an unused output path.

```sh
make metallang
./metallang check examples/induction.kn --no-solver
python3 -B -m evaluation.proof_tasks.naturals
python3 -B -m evaluation.proof_tasks.addition
python3 -B -m unittest discover -s evaluation/proof_tasks -v
make prepare-comparison
.venv/bin/python -B -m evaluation.proof_tasks.addition --collect build/my-addition.json
```

The [driver](addition.py) extracts a standalone Lean module from the pinned definition and proof files. It does not load precompiled task modules. Each checker must reject four altered files, one per law, with the right side replaced by its successor. All 12 were rejected. Each timed run must return the expected exit status and transcript. Source tokens use `o200k_base` on the complete measured files, including whitespace and imports. They exclude dependencies, prompts, failed attempts and repairs.

### What the clock includes

Each block launches all three tools in shuffled order, one process at a time. Two warmup blocks precede 30 measured blocks (seed 173912). The [launcher](../distance/measure.c) clocks process creation through exit, including startup, reading the module and checking the proofs. It records user plus system CPU time and peak resident memory from `wait4`. Worker threads can use more CPU time than the elapsed interval. Separate replay, source generation and negative controls run outside the timer.

On a shared Linux i9-14900HX the paired geometric mean of Metal Lang elapsed time divided by Bend time was 0.00441 [0.00390, 0.00494]. Against Lean it was 0.00332 [0.00295, 0.00375]. The simultaneous 95% intervals use 10,000 paired bootstrap draws with a Bonferroni correction for the two comparisons. Startup, libraries, caches, trusted code and the kinds of proofs each tool supports differ. This small pilot leaves proof effort and the full suite unscored.

The [initial run](../../bench/proof-addition-initial.json) timed the commands from Python. The [first native run](../../bench/proof-addition-native.json) moved timing to the shared C launcher. The published run repeats that method after bounding the separate Lean translation. All three archives use the same checked files and executables. The driver verifies those identities and keeps the observations separate.

## Lists in three languages

[Metal Lang source](../../examples/sequences.kn) · [Lean definitions](Tasks.lean) · [Lean proofs](Reference.lean) · [Bend source](Sequences.bend) · [Raw trials](../../bench/proof-sequences.json) · [Summary](../../docs/proof-sequences.csv)

PT-004 through PT-006 ask whether reversing twice restores the input, mapping a total function preserves length and append associates. All three checkers accepted the list proofs. Each rejected three altered claims, one per proposition. These are public development results. The exact statements still need independent approval before scoring.

The [translator](sequences.py) parses one complete Metal Lang block of recursive definitions and equations, generating structural induction and at most 32 rounds of rewriting per case. It supports the subset used here. The [bridge](SequenceBridge.lean.inc) proves that all three definitions agree with the pinned definitions on arbitrary inputs. The translated proofs must then have the exact PT-004, PT-005 and PT-006 types. Lean 4.34.0 reports no axiom dependencies for the 13 declarations and `leanchecker` replays the modules. The [tests](test_sequences.py) replace reversal with identity, which also satisfies involution but fails the agreement check.

The [model of the general rules](../../proofs/Sequences.lean) has a separate [verification boundary](../../docs/verification.md#list-equality). Neither replay is in the timed path. The Bend translation is manual. It uses a template function parameter for map and carries equality witnesses through the reversal proof to accommodate affine use. The tools differ in libraries, generality and proof representation.

### Observed checking costs

| Checker | Elapsed ms | CPU ms | Peak KiB | Source tokens | Source bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metal Lang | 0.696149 | 0.529 | 532 | 186 | 496 |
| Lean | 236.284855 | 261.96 | 493,644 | 449 | 1,341 |
| Bend | 194.258409 | 529.584 | 124,424 | 1,300 | 3,161 |

The table and CSV use the 15th sorted measurement of 30 for each metric (nearest-rank p50). Each observation checks an entire file, including startup. CPU time sums user and system time across threads. Peak memory comes from `wait4`. Source counts use `o200k_base` on complete files, including whitespace. They exclude imported libraries, prompts, unsuccessful attempts and repairs. They cannot measure authoring effort or tokens per independently correct result.

The [runner](list_cost.py) uses five fresh processes in each shuffled block on a shared Linux i9-14900HX, with seed 513781, two warmup blocks and 30 measured blocks. Three commands check lists. Two check the unchanged addition file with Metal Lang before and after adding list proofs. The [launcher](../distance/measure.c) measures process creation through exit. The audit, altered inputs and token counts run outside the timer.

Paired geometric mean elapsed time ratios were 0.00372 [0.00323, 0.00430] for Metal Lang divided by Bend and 0.00309 [0.00266, 0.00354] for Metal Lang divided by Lean. On addition the current compiler divided by the previous one was 1.090 [0.947, 1.240]. This interval includes both a speedup and a slowdown. The simultaneous 95% intervals use 10,000 paired bootstrap draws with a Bonferroni correction across all three comparisons. This small pilot gives no evidence of general proof-system leadership.

### Reproduce the list checks

Use the dependencies from the [addition run](#reproduce-the-checks). The [prior compiler builder](../builds/prior_compiler.py) needs GNU patch and binutils. It restores the earlier compiler in a temporary tree and checks all 46 assembly inputs before building. Run from the repository root on Linux x86-64 using new output paths.

```sh
make metallang cross
./metallang check examples/sequences.kn --no-solver
PYTHONPATH=. python3 -B tests/sequences.py
python3 -B -m evaluation.proof_tasks.sequences
python3 -B -m evaluation.proof_tasks.list_cost
make proof-controls
make prepare-comparison
python3 -B -m evaluation.builds.prior_compiler build/previous
.venv/bin/python -B -m evaluation.proof_tasks.list_cost --collect build/my-lists.json --previous build/previous
```

## Sets in three languages

[Metal Lang](../../examples/sets.kn) · [Lean statements](Tasks.lean) · [Lean proofs](Reference.lean) · [Bend](Sets.bend) · [Raw trials](../../bench/proof-sets.json) · [CSV](../../docs/proof-sets.csv)

PT-007 requires exact representation equality after self-union, including trailing false bits. PT-008 quantifies over both inputs and every natural index. Metal Lang and Bend state the second law as Boolean equality. The [Lean bridge](SetBridge.lean.inc) converts the equality into the catalog biconditional. The second argument may be shorter, longer or empty.

The [independent parser](sets.py) reads the two-argument Boolean list and natural-index subset used here. It translates each branch, generalizes the split parameters, generates the case tree and tries at most 32 rounds of rewriting per branch. Two agreement theorems relate the translated functions to the reference definitions on every input. Both exact catalog types must follow from the translated proofs. Lean and `leanchecker` replayed all eight declarations without axiom dependencies. The [tests](test_sets.py) include true but weaker propositions and a membership function that can see only bit zero. Bend's correspondence was reviewed manually.

| Checker | Elapsed ms | CPU ms | Peak KiB | Source tokens | Source bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metal Lang | 0.517009 | 0.371 | 532 | 111 | 312 |
| Lean | 142.419818 | 152.952 | 494,672 | 426 | 1,370 |
| Bend | 99.456186 | 286.482 | 115,244 | 451 | 1,436 |

The [driver](set_cost.py) assembles one standalone Lean file from the pinned definitions, statements and reference proofs. All three tools rejected two false claims before timing. The first replaces the union with the empty list. The second drops the right operand from the membership condition. The [record checks](test_set_cost.py) cover every trial, including warmups. The run used Bend 2.0.40, Lean 4.34.0 and the assembly checker with no solver on a shared Linux i9-14900HX.

Each column reports the lower median over 30 measured blocks following two warmups. Each block launched five processes in shuffled order with seed 741152. The [launcher](../distance/measure.c) times process creation through exit. Separate replay, translation and mutation tests are outside this interval. The token count uses `o200k_base` on the full measured source, excluding dependencies, prompts and repairs.

The geometric mean of paired Metal Lang elapsed time divided by Lean time was 0.00346 [0.00313, 0.00382]. Against Bend it was 0.00483 [0.00441, 0.00528]. The third pair ran the unchanged list example on the current and previous Metal Lang compilers. Its ratio was 1.030 [0.926, 1.145], leaving the change unresolved. The intervals are simultaneous 95% estimates over three comparisons, with 10,000 bootstrap draws and Bonferroni correction. Different libraries, startup costs and proof procedures limit interpretation. These are public, unscored observations. Authoring effort, independent approval and executable binding remain open.

### Reproduce the set checks

Run from the checkout root. The [archived driver](history/bits/set_cost.py) records the original inputs. Collecting new times now rebuilds both the [paired recursion checker](../builds/history/bits-kern.lock) and its [predecessor](../builds/history/lex-kern.lock). Use a new output file.

```sh
make metallang metallang-cross
./metallang check examples/sets.kn --no-solver
PYTHONPATH=. python3 -B tests/sets.py
python3 -B -m evaluation.proof_tasks.sets
python3 -B -m evaluation.proof_tasks.set_cost
make proof-controls
make prepare-comparison
.venv/bin/python -B -m evaluation.proof_tasks.set_cost --collect build/my-sets.json
```

## What each statement asks

| Task | Quantification and property |
| --- | --- |
| PT-001 | Addition by recursion on the left has zero as a right identity for all naturals. |
| PT-002 | The same addition associates for arbitrary triples. |
| PT-003 | Swapping arbitrary arguments preserves the sum. |
| PT-004 | Reversing a finite list twice returns the original list, for any element type. |
| PT-005 | Mapping an arbitrary total function preserves list length, including when the result type changes. |
| PT-006 | Concatenating three lists gives the same sequence under both groupings. |
| PT-007 | A finite set is a membership bit list with absent trailing bits interpreted as false. Union with itself returns the original representation. |
| PT-008 | For every index, membership in the union is equivalent to membership in at least one operand, including unequal lengths. |
| PT-009 | Insertion sort produces a permutation of every input list of naturals in nondecreasing order. |
| PT-010 | Sorting that output again preserves it exactly. |
| PT-011 | Given a nondecreasing function from indices to naturals, binary search in any finite half-open interval succeeds exactly when it contains the key. The split sizes sum to the nonpivot length and differ by at most one. Fuel equals the initial length. |
| PT-012 | Checked natural subtraction returns a value exactly when adding it to the subtrahend recovers the minuend. Failure is equivalent to underflow. |
| PT-013 | At every bit width, adding a list of bit vectors agrees with a natural-number recurrence reducing each sum modulo the word range. |
| PT-014 | For an immutable source and a separate destination, a recursive byte copy writes the source bytes at the requested offset and leaves every other address unchanged. Addresses are mathematical naturals. |
| PT-015 | For any prefix, suffix and initial accumulator, the tail-recursive sum equals the initial value plus both independent sequence totals. |
| PT-016 | Starting from a nonnegative signed integer, every finite sequence of increments and zero-guarded decrements leaves a nonnegative value. |
| PT-017 | Read permission holds exactly for histories with a successful login followed only by reads. The program consumes newest-first histories. A revocation or failed login closes access. |
| PT-018 | Every valid FIFO remains within its capacity after any sequence of pushes and pops. Every push to a full queue leaves it unchanged. |
| PT-019 | Each data bit is prefixed by one and a zero terminates the frame. Decoding a serialized bit list with any trailing stream returns the list and that exact suffix. |
| PT-020 | Every successful decode consumes a nonempty prefix whose bits equal the canonical frame. |
| PT-021 | With nondecreasing natural clock readings, time remaining to a fixed deadline cannot grow. After expiry it stays zero. |
| PT-022 | Two constant byte writes to disjoint intervals commute at every address in a sequential memory model. |
| PT-023 | Appending the parity bit yields even parity. Flipping any one bit of any even-parity word yields odd parity, including a flip of the check bit. |
| PT-024 | With one fixed old and new record, arbitrary sequences of staging either field, publishing and crashing can expose only the old or the new whole record. Staging both fields and publishing survives a modeled crash. |

## Checking and limits

The harness verifies SHA-256 pins for the entire statement module, proof module and v0.1.0 catalog. This catches edits to shared definitions as well as theorem text. Lean must report source revision `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`. Each run uses a fresh module search directory and Lean trust level zero. An independent audit module checks every selected proof against the exact proposition. The harness requires the full `#print axioms` transcript for every reference declaration to report no axiom dependencies. The bundled checker replays the model and proof modules. The tests also substitute a weaker theorem and break the successful branch of binary search. Both must fail checking.

The Lean kernel, distribution and its `Init` library, elaborator tooling, host, and evaluator remain trusted. Bundled replay uses the same Lean toolchain. The transcript records the executable hashes. The source pins here are development guards. Independent custody of the full dependency closure, available lemma budget, approved statement selection and comparison policy is still necessary.

The results apply only to the displayed mathematical models. For example, PT-022 assumes disjointness and says nothing about a hardware memory model. PT-024 assumes an atomic publication step and loss of unpublished state on a crash. It does not establish filesystem durability. None of these checks certifies Metal Lang code, an emitted image or a benchmark result. All catalog statuses remain `NOT_RUN` pending independent preregistration and implementation binding.
