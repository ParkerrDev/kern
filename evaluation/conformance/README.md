# Public language controls

These 1,230 development instances exercise all 24 BS-CONFORM families. Each family has 20 positive and 20 negative programs or input scenarios, except error handling and concurrency with 21 of each, shifts, axioms, cache invalidation and pattern exhaustiveness with 24 of each, nondeterminism with 32 of each, foreign layout with 34 of each, lifetimes with 36 of each, aliasing with 39 of each, bounds with 44 of each and division with 52 of each. In total 615 positive and 170 negative cases execute. The other 445 require a specific compiler rejection. The run also compares 45 proof-bearing images to proof-free builds and 39 borrowing programs to direct storage versions.

All recipes, seeds and observations here are public. This harness has no acceptance authority. Every catalog status remains `NOT_RUN`. A separate evaluator must supply the withheld share of at least 20% and govern any scored evaluation. No private fixtures or access paths are used here.

## Reproduce

Use Python 3.10 or newer on Linux from the repository root. The harness uses the standard library. Build the compiler and install its solver before collecting observations. The session cases require a trusted local ELF solver under `.venv/bin/z3` and a Linux filesystem and user permitted to acquire a read lease. A fresh solver fallback does not satisfy a cache hit. The offline secret controls use GNU as and ld on x86-64. AArch64 export and direct emulated builds need Clang's AArch64 assembler and LLD with the `aarch64elf` target. The lookup accepts `clang` and `ld.lld` or their versioned names, including `clang-18` and `ld.lld-18` on Ubuntu 24.04. No ARM sysroot is needed. Native replay requires only Python, the same sources and the trusted bundle.

```sh
make metallang metallang-cross solver
python3 -B -m unittest discover -s evaluation/conformance
python3 -B -m evaluation.conformance inventory
python3 -B -m evaluation.conformance emit --family ownership
python3 -B -m evaluation.conformance run --log build/public-x86.jsonl
python3 -B -m evaluation.conformance run --emulate --log build/public-emulated.jsonl
python3 -B -m evaluation.layout_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.cache_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.axiom_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.bounds_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.shift_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.pattern_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.schedule_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.alias_evidence build/public-x86.jsonl build/public-emulated.jsonl
python3 -B -m evaluation.lifetime_evidence build/public-x86.jsonl build/public-emulated.jsonl
```

The default run builds and executes on Linux x86-64. The optional emulated run uses `metallang-cross` and `qemu-aarch64-static`. Restrict either run with `--family`. Commands create new logs exclusively or write JSON lines to stdout when no path is provided. Use a fresh path for every attempt.

For native Linux AArch64, cross-compile on x86-64 first.

```sh
python3 -B -m evaluation.conformance export build/public-arm
```

Transfer the complete new directory and use the same checkout on the AArch64 machine.

```sh
python3 -B -m evaluation.conformance replay build/public-arm --log build/public-arm.jsonl
```

Export collects build observations only, including the rejection, erasure and offline host checks. Replay checks the build log, local recipe selection, harness digests, embedded modules and image bytes before executing all 785 runnable cases in 1,758 invocations. It records the build log digest. Adding `--emulate` to replay is a supplemental check on x86-64. Never execute an untrusted compiler or an untrusted bundle. SHA-256 detects changed contents relative to a trusted digest. The logs have no signatures or sandbox.

Earlier published native runs cover the selections and compiler revisions shown in their original receipts. A regression check preserves the ordered fixture digests of earlier selections of 602, 684, 732, 780, 820, 844, 876, 954, 1,002, 1,050, 1,098 and 1,166 cases. Recreate the bundle after changing the harness or selection.

## Task profiles

The default backend matched all 1,230 public cases on each target. All 785 executable digests per target matched the [loop rotation run](#division-and-remainder). Cross-building and replaying the 785 AArch64 executables under QEMU also passed.

The [profile comparison](../evidence/profiles.json) selects all 657 original recipes containing `--io`, including invalid flag combinations. Only the optimized command adds `--opt`. On each target and profile, 150 expected compiler rejections and 663 runtime replies matched, including expected failures. Among 507 accepted fixtures, 329 x86-64 and 506 AArch64 images changed. These are counts of cases in the existing suite. Running them twice adds no new catalog cases or acceptance results.

The [argument scanner run](../evidence/scan.json) matched 657 recipes per target and profile, including 150 expected rejections. Of the 507 accepted programs, only `BS-CONFORM-0013-public-09-positive` and `BS-CONFORM-0013-public-10-positive` changed executable bytes, both under `--opt`. The [first run](../evidence/scan-initial.json) before recoverable errors had the same images. The full default runs matched 1,230 public cases per target, and all 785 AArch64 exports passed under emulation. The [argument tests](../../tests/arg_scan.py) cover recovery and page boundaries separately.

After adding [natural induction](../../docs/language.md#natural-induction), [both task profiles](../evidence/induction.json) matched the expected replies and preserved all 507 accepted program images per target and profile. Both default runs matched 1,230 cases and all 785 prior executable hashes. The 785 AArch64 exports passed emulated replay. [Dedicated proof tests](../../tests/induction.py) cover the additional language rules outside this catalog selection.

The [loop check revision](../evidence/stream.json) matched all 657 task recipes per profile and target, including 150 expected rejections. The other 507 executables in each profile matched the SIMD revision byte for byte. Both default runs also matched all 1,230 cases and all 785 prior executable hashes per target. The 785 cross-built AArch64 programs passed emulated replay. [Separate tests](../../tests/shift_registers.py) exercise the new code paths directly.

The [SIMD revision](../evidence/vector.json) repeated both profiles. On each architecture, the 507 accepted recipes in each profile reproduced every corresponding executable from the previous compiler. These particular fixtures exercise no changed binaries. The [dedicated tests](../../tests/vector.py) check for vector instructions and compare actual output, errors, control paths and maps against three compiler controls. The [distance programs](../distance/README.md#checked-simd) also exercise the new paths.

The [reader](../profiles.py) regenerates each recipe, verifies the command, diagnostic or executable identity, and checks the recorded result against the public oracle. Worker outputs keep their lane ordering rules. For synthetic opaque input, the runner compares the streams as it executes. The log withholds those streams. Its verifier can check only the recorded lengths, redaction, command and return status for those executions.

```sh
make metallang metallang-cross
python3 -B -m evaluation.profiles --collect build/task-profiles > build/task-profiles.json
python3 -B -m evaluation.profiles --verify evaluation/evidence | cmp - evaluation/evidence/profiles.json
python3 -B -m evaluation.profiles --verify evaluation/evidence/scan | cmp - evaluation/evidence/scan.json
python3 -B -m evaluation.profiles --verify evaluation/evidence/induction | cmp - evaluation/evidence/induction.json
python3 -B -m evaluation.profiles --verify evaluation/evidence/stream | cmp - evaluation/evidence/stream.json
python3 -B -m evaluation.profiles --verify evaluation/evidence/vector | cmp - evaluation/evidence/vector.json
python3 -B -m unittest evaluation.test_profiles
```

Supply a new collection directory. The archived logs cover [x86-64 fast](../evidence/profiles-x86_64-fast.jsonl.gz), [x86-64 optimized](../evidence/profiles-x86_64-optimized.jsonl.gz), [AArch64 fast](../evidence/profiles-aarch64-fast.jsonl.gz) and [AArch64 optimized](../evidence/profiles-aarch64-optimized.jsonl.gz). Each log includes its environment and compiler identity. AArch64 execution used QEMU. The comparison leaves native AArch64 testing, independent conformance and whole-compiler equivalence open.

## Scope

| Family | What the public pairs exercise |
| --- | --- |
| ownership | Move-only immutable arrays, second transfers, conditional moves, length and element reads |
| aliasing | Shared and exclusive borrows of task buffers, words and scalar globals, nested reborrows, call effects and erasure |
| lifetimes | Lexical visibility in blocks, branches, initializers and call frames. No borrowed references |
| initialization | Zero-initialized global storage, initialized locals and self-reads in initializers |
| bounds | Guarded array indices at both ends and byte and word storage traps |
| overflow | Signed addition, subtraction and product boundaries, with runtime subtraction traps |
| division | Zero divisors, signed truncation and remainder, minimum integer over negative one |
| shifts | Signed i64 left shift with overflow detection, arithmetic and logical right shifts, zero and extreme counts. The oracle uses mathematical products and floor division |
| casts | Narrowed u8 and i32 parameter ranges, byte stores and emission. No general cast operator |
| pattern_exhaustiveness | Closed enum and Boolean domains, type extension, missing and repeated labels, named type boundaries, nested matches and per-arm proof obligations |
| error_handling | Seven fallible I/O operations, propagation, reporting and explicit recovery. A try handler must return |
| effects | Calls from safe code, laws and impossibility claims to pure versus raw helpers |
| capabilities | Coarse task I/O admission, directly and inside helpers. No descriptor-level isolation |
| foreign_layout | Little-endian integer widths, nested field paths, alignment, byte capacity, checked narrowing, bounds and loan permissions |
| proof_holes | Symbolic obligations under laws, impossibility claims, local proofs and postconditions with and without the solver |
| axioms | Named predicates, conditional laws, direct and transitive dependencies, source policy, erasure and scope |
| diverging_proofs | Declaration order excludes self-recursive mathematical definitions, including unbounded descent |
| preconditions | Guarded calls and near-miss lower, upper, exclusion and interval guards |
| cache_invalidation | Fresh verification, identical reuse, relevant and conservative invalidation, changed claims and disabled solver |
| erasure | Ghost definitions and laws leave executable bytes unchanged. A run-time reference to a ghost definition fails |
| cancellation | Process SIGINT during task input. A marker synchronizes interruption while the input pipe stays open. No resource cleanup or scheduler guarantee |
| concurrency | One eager split, independent operands, read-only snapshots, ownership restrictions and a mandatory successful join |
| secret_logging | Opaque bearer input, ordinary public output, prohibited conversions and diagnostics, denied release before TLS |
| nondeterminism | Bounded process groups, per-worker record order, exact joins, isolation, authority, invalid inputs and rejected results |

### Division and remainder

BS-CONFORM-0007 uses [52 public pairs](arithmetic.py). The 32 new pairs pass a run-time value to a procedure with a literal divisor. The independent integer oracle computes the magnitude of the quotient, applies its sign and reconstructs the remainder by subtraction. The cases include both extremes of signed and unsigned words, negative divisors and inexact divisions. Faulting partners must reject zero or minimum signed integer divided by negative one before printing. The [extractor](../division_evidence.py) verifies the complete log and checks all 104 division cases, including 134 invocations and ten compile-time rejections per target.

[These results](../evidence/division.json) cover native x86-64 and emulated AArch64. Each full run matched 1,230 cases. Of the preceding 1,166 fixtures, 118 produced different executable bytes per target. The separate export also passed all 785 executable cases under emulation. To extract them from the complete public logs, run `python3 -m evaluation.division_evidence HOST_LOG ARM_LOG`. For the separate test of every representable power of two, build `make metallang metallang-cross build/kern-frame build/kern-head` and run `PYTHONPATH=. python3 -B tests/rotation.py`.

### Integer record layout

BS-CONFORM-0014 uses [34 public pairs](layouts.py). Python packs the expected byte strings independently. The [extractor](../layout_evidence.py) checks each compiler diagnostic, exact output and exit status in [both reports](../evidence/layouts.json). The full 1,166-case runs matched on x86-64 and emulated AArch64. The separate AArch64 export and emulated replay also matched. Native AArch64 validation of this selection is pending.

Run `PYTHONPATH=. python3 -B tests/layouts.py` after building both compilers. The [additional checks](../../tests/layouts.py) require Clang, GCC, GNU objcopy, Lean with leanchecker, QEMU and the solver. They compare 32 generated layouts against C objects compiled for both targets, exercise partial transfers, test broken variants and replay the [alignment and bounds proofs](../../proofs/Layouts.lean). This covers integer data exchange through Linux streams. It leaves foreign function calls and the full boundary inventory open.

### Proof cache invalidation

BS-CONFORM-0020 exercises [24 public pairs](cache.py). Each case starts a session, verifies a file, repeats the same request for a hit and then builds from a second path. The [extractor](../cache_evidence.py) checks the exact three responses and query counts, every output byte and the diagnostics on failure. The [observations](../evidence/cache.json) include 8 final hits, 16 new successful checks and 24 rejections per target. The invalid programs change an implementation, law, impossibility claim, transitive helper, postcondition, precondition, solver policy or local proof.

All 1,098 public cases matched on Linux x86-64 and emulated AArch64. The separate AArch64 export and emulated replay also matched. [Additional tests](../../tests/session.py) cover same-path edits, changes to external laws, assumptions, provider identity, bit faults and failed publication.

### Conditional assumptions

BS-CONFORM-0016 uses [24 public pairs](axioms.py). The harness supplies a reviewed source and a graph independently of the compiler. It computes reachability by walking the graph, writes the expected target-specific policy and checks that the compiler leaves it unchanged. The [extractor](../axiom_evidence.py) recomputes policy hashes and verifies all [48 outcomes per target](../evidence/axioms.json). False laws, reachable cases, inconsistent predicates, forbidden uses, changed definitions and incorrect dependency sets must fail at the expected diagnostic and preserve an existing artifact.

Each positive case exercises four inputs around a clamping interval. It also requires identical images with and without the proof declarations. All 1,050 public cases matched on Linux x86-64 and emulated AArch64. The separate AArch64 export replay matched under emulation. These checks cover scoped conditional premises. They establish no general consistency theorem or independent certification.

### Store evaluation order

The [48 additional bounds cases](arithmetic.py) in BS-CONFORM-0005 use two arrays, one element apart in capacity. A procedure call in each store writes a dot. Each positive program emits four dots and a sum. A negative subscript must emit one dot before the first store traps. An index at the smaller array's capacity permits the first store but traps after the second dot. The six smaller capacities include 4,095 and 4,096 to exercise the two AArch64 compare encodings.

The [extractor](../bounds_evidence.py) checks complete runs before saving the [88 bounds observations per target](../evidence/bounds.json). All 1,002 cases matched on x86-64 and emulated AArch64. The exported AArch64 set also replayed with zero mismatches.

### Borrowing

BS-CONFORM-0002 checks [task storage permissions](../../docs/tasks.md#borrowing-task-storage) on byte buffers, word arrays and scalar globals. The [reference evaluator](aliasing.py) keeps a tree of loans over two distinct locations. In 30 pairs one access changes. Another nine pairs move a write through a chain of one, three or nine calls across a shared borrow boundary. Each valid program has a direct storage version whose machine bytes must match. The negative cases require E96, E97 or E98 and must preserve a prior executable.

The [extractor](../alias_evidence.py) checks the complete 954-case run before saving [78 observations per target](../evidence/borrows.json). Native x86-64 and emulated AArch64 had zero mismatches. The public checks cover whole globals and lexical blocks. References inside containers, general reference parameters and heap lifetimes remain outside the language.

### Loop lifetimes

The [32 additional cases](bindings.py) in BS-CONFORM-0003 pair each of 16 task programs with one out-of-scope reference that must produce E17. Positive programs use 8 to 23 initializers, repeat a name in sibling branches and read an outer value on every inner iteration. The oracle checks zero, one and five outer iterations. The [extractor](../lifetime_evidence.py) checks the complete 876-case selection and records [all 72 lifetime cases](../evidence/lifetimes.json) on native x86-64 and emulated AArch64. Both complete runs and the separate AArch64 replay reported zero mismatches. Earlier selections remain pinned separately.

### Worker output

The [first 40 scenarios](schedules.py) in BS-CONFORM-0024 check the [worker rules](../../docs/tasks.md#worker-groups). Each positive scenario runs three times. Each worker writes four-byte records carrying its index, group width, local sequence and a computed byte. The oracle accepts any interleaving that preserves every worker's exact records in order. It also checks the parent suffix, exit and stderr. Eight negative scenarios require compiler rejection and twelve require an execution failure. Four failures run with SIGCHLD ignored to make joining impossible. The other families retain their original output rules.

The 24 additional cases use ordered stdout. The twelve positive programs run three times and must emit the exact concatenation of variable-length streams, followed by a parent byte. Six negative cases require rejection for missing authority or a wrong signature. Six require a trap for a bad limit or callback result.

The [current worker extract](../evidence/pool/schedules.json) covers 64 cases in both 1,230-case runs. Each target produced 114 execution results and 14 compile-time rejections. The [replay](../test_schedules.py) matches every accepted program's digest to the separate default-profile run. These scenarios exercise the existing worker groups. The [pool tests](../../tests/pool.py) separately check transfers, contention, interrupted copies, failed startup and all legal packet lengths on native x86-64 and emulated AArch64.

The [extractor](../schedule_evidence.py) checks the signal policy and both complete log formats. The [64-case observations](../evidence/ordered.json) come from the 844-case run on native x86-64 and emulated AArch64. The [earlier 40 cases](../evidence/schedules.json) retain their original 820-case selection. These are finite examples. They do not establish fairness, termination or a general scheduler proof.

### Pattern exhaustiveness

The [48 new cases](patterns.py) in BS-CONFORM-0010 include eight tables with 1 to 64 labels in varying orders. Expected results come from a lookup by name. Four negative programs change only the enum declaration. The rest exercise omissions, duplicates, type mismatches, invalid proof obligations and the task boundary. The [observations](../evidence/patterns.json) record the actual rejection code or the image digest and each execution as an exit status, stdout bytes and stderr bytes in hex. The [extractor](../pattern_evidence.py) checks each result and accepts complete pinned runs of 780, 820, 844, 876 or 954 cases with no mismatches. The recorded targets are native x86-64 and emulated AArch64. These results cover fieldless enums and Booleans. The [proof model](../../proofs/Patterns.lean) and [native checks](../../tests/patterns.py) state their own limits.

### Checked shifts

The [public observations](../evidence/shifts.json) retain the 48 shift results from each 732-case run. They include the case, fixture and executable digests, actual output bytes and exit status. The two full runs reported zero mismatches. The [extractor](../shift_evidence.py) verifies their selection, order, receipt and all shift results. These are local x86-64 and emulated AArch64 controls. The earlier native ARM run did not exercise these instructions.

The [instruction checks](../../tests/shifts.py) cover all 64 legal counts, both boundaries of each left-shift range, and the first overflowing values on each side. They also check counts whose low six bits alone would be legal. The [arithmetic model](../../proofs/Shifts.lean) proves that reversing a left shift with arithmetic right shift recovers the input exactly when the product fits. The model assumes that each instruction implements its stated bit-vector operation.

### Concurrent predicates

The [pair controls](isolation.py) exercise the [single split](../../docs/language.md) in BS-CONFORM-0021. The independent evaluator computes both predicates on the same original integers, then uses their conjunction to select a result. A guard in one operand cannot discharge a division, overflow, index or call obligation in the other. The tests also reject moving a shared input array inside either operand, nesting a split, introducing a second split or mixing the split with I/O or raw authority.

One negative runs the same executable as its healthy control. The disposable child inherits an ignored SIGCHLD disposition, so Linux reaps the child of that executable without providing a join status. The required outcome is 74 with no output. Replacing the pair with a serial conjunction would give the wrong outcome. The single-threaded runner leaves the parent process's signal handling intact. These cases exercise the minimal capability in SAF-011. They establish no general shared-mutation, atomic, scheduling, fairness or liveness claim.

### Opaque input

BS-CONFORM-0023 covers the [one-use bearer capability](../../docs/tasks.md#opaque-bearer-input) added in revision `d117ab5`. Paired handlers differ in how they use public storage and the opaque name. The negative member must report E82 for direct output, nested copying, indexing, arithmetic, procedure calls, branching or error handling involving the opaque value. The legal member builds a request prefix, attempts release without an authenticated connection, handles the denial and emits an independently predicted public value. Unexpected release reaches exit 99.

The compiler emits network task modules. The runner embeds each one in the unmodified production network host with [x86-64](offline-x86_64.s) or [AArch64](offline-aarch64.s) test-only definitions. Signal setup and idle cleanup are inert. Reaching a transport, file output adapter or timer exits 125. The host itself runs the initial authorization check. No socket, accepted credential or real TLS connection is involved. The receipt links the exact compiled module bytes to their position in the final executable.

The harness supplies synthetic streams of length 0, 1, 1,024 and 1,025. Denial precedes reading them. This checks output behavior at the denied boundary. Valid TLS release and token parsing need the separate [bearer tests](../../tests/bearer.py). Metal Lang has no general container reflection, default debug formatter, sanctioned redacted view or general secret serialization API. The tests cover the supported representation and output paths only. They do not prove full information flow, memory erasure, side-channel protection or LAW-021 and LAW-022.

## Observations

The generator reads the authenticated public catalog and binds each recipe to its source and template digest. Expected values come from the [language rules](../../docs/language.md), [task semantics](../../docs/tasks.md), explicit Linux errors and small Python integer, array and control-flow evaluators. Byte strings in a recipe use a one-to-one Latin-1 mapping. Trace streams are hex except for opaque-input executions. Those compare all three streams in memory and omit their bytes from logs even on a mismatch or timeout. The runner records the synthetic input length and process status.

Every build starts with an existing output and uses a fresh private directory. Compiler rejection must preserve the output bytes and produce the expected structured error. Successful artifacts must be native executables for the requested target. The runner checks exact exit status and both streams. A timeout, signal mismatch, missing tool, changed environment or unexpected rejection returns nonzero. Per-case errors retain the trace and execution continues. A complete receipt ends with a summary and the SHA-256 of all preceding JSON lines including newlines. An incomplete receipt cannot support replay.

These controls give counterexamples when an implementation disagrees with a public rule. Matching a finite set cannot prove compiler soundness or the full memory, authority or verification requirements.
