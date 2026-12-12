# Public language controls

These 684 development instances exercise 17 of the 24 BS-CONFORM families. Each family has 20 positive and 20 negative programs or input scenarios, except error handling and concurrency with 21 of each. In total 342 positive and 56 negative cases execute. The other 286 require a specific compiler rejection. The run also compares 20 proof-bearing images to separately compiled proof-free programs.

All recipes, seeds and observations here are public. This harness has no acceptance authority. Every catalog status remains `NOT_RUN`. A separate evaluator must supply the withheld share of at least 20% and govern any scored evaluation. No private fixtures or access paths are used here.

## Reproduce

Use Python 3.10 or newer on Linux from the repository root. The harness uses the standard library. Build the compiler and install its solver before collecting observations. The offline secret controls use GNU as and ld on x86-64. AArch64 export and direct emulated builds need Clang's AArch64 assembler and LLD with the `aarch64elf` target. The lookup accepts `clang` and `ld.lld` or their versioned names, including `clang-18` and `ld.lld-18` on Ubuntu 24.04. No ARM sysroot is needed. Native replay requires only Python, the same sources and the trusted bundle.

```sh
make kern kern-cross solver
python3 -B -m unittest discover -s evaluation/conformance
python3 -B -m evaluation.conformance inventory
python3 -B -m evaluation.conformance emit --family ownership
python3 -B -m evaluation.conformance run --log build/public-x86.jsonl
python3 -B -m evaluation.conformance run --emulate --log build/public-emulated.jsonl
```

The default run builds and executes on Linux x86-64. The optional emulated run uses `kern-cross` and `qemu-aarch64-static`. Restrict either run with `--family`. Commands create new logs exclusively or write JSON lines to stdout when no path is provided. Use a fresh path for every attempt.

For native Linux AArch64, cross-compile on x86-64 first.

```sh
python3 -B -m evaluation.conformance export build/public-arm
```

Transfer the complete new directory and use the same checkout on the AArch64 machine.

```sh
python3 -B -m evaluation.conformance replay build/public-arm --log build/public-arm.jsonl
```

Export collects build observations only, including the rejection, erasure and offline host checks. Replay checks the build log, local recipe selection, harness digests, embedded modules and image bytes before executing all 398 runnable cases in 1,019 invocations. It records the build log digest. Adding `--emulate` to replay is a supplemental check on x86-64. Never execute an untrusted compiler or an untrusted bundle. SHA-256 detects changed contents relative to a trusted digest. The logs have no signatures or sandbox.

Earlier published native runs cover the selections and compiler revisions shown in their original receipts. A regression check preserves the ordered fixture digests of the earlier 602 cases. Recreate the bundle after changing the harness or selection.

## Scope

| Family | What the public pairs exercise |
| --- | --- |
| ownership | Move-only immutable arrays, second transfers, conditional moves, length and element reads |
| lifetimes | Lexical visibility in blocks, branches, initializers and call frames. No borrowed references |
| initialization | Zero-initialized global storage, initialized locals and self-reads in initializers |
| bounds | Guarded array indices at both ends and byte and word storage traps |
| overflow | Signed addition, subtraction and product boundaries, with runtime subtraction traps |
| division | Zero divisors, signed truncation and remainder, minimum integer over negative one |
| casts | Narrowed u8 and i32 parameter ranges, byte stores and emission. No general cast operator |
| error_handling | Seven fallible I/O operations, propagation, reporting and explicit recovery. A try handler must return |
| effects | Calls from safe code, laws and impossibility claims to pure versus raw helpers |
| capabilities | Coarse task I/O admission, directly and inside helpers. No descriptor-level isolation |
| proof_holes | Symbolic obligations under laws, impossibility claims, local proofs and postconditions with and without the solver |
| diverging_proofs | Declaration order excludes self-recursive mathematical definitions, including unbounded descent |
| preconditions | Guarded calls and near-miss lower, upper, exclusion and interval guards |
| erasure | Ghost definitions and laws leave executable bytes unchanged. A run-time reference to a ghost definition fails |
| cancellation | Process SIGINT during task input. A marker synchronizes interruption while the input pipe stays open. No resource cleanup or scheduler guarantee |
| concurrency | One eager split, independent operands, read-only snapshots, ownership restrictions and a mandatory successful join |
| secret_logging | Opaque bearer input, ordinary public output, prohibited conversions and diagnostics, denied release before TLS |

The seven gaps are alias permissions, shifts, exhaustive matching, foreign layouts, axiom management, proof cache invalidation and nondeterminism. `inventory` gives their catalog IDs and reasons. Rejecting unknown syntax does not count as a semantic check.

### Concurrent predicates

The [pair controls](isolation.py) exercise the [single split](../../docs/language.md) in BS-CONFORM-0021. The independent evaluator computes both predicates on the same original integers, then uses their conjunction to select a result. A guard in one operand cannot discharge a division, overflow, index or call obligation in the other. The tests also reject moving a shared input array inside either operand, nesting a split, introducing a second split or mixing the split with I/O or raw authority.

One negative runs the same executable as its healthy control. The disposable child inherits an ignored SIGCHLD disposition, so Linux reaps the child of that executable without providing a join status. The required outcome is 74 with no output. Replacing the pair with a serial conjunction would give the wrong outcome. The single-threaded runner leaves the parent process's signal handling intact. These cases exercise the minimal capability in SAF-011. They establish no general shared-mutation, atomic, scheduling, fairness or liveness claim.

### Opaque input

BS-CONFORM-0023 covers the [one-use bearer capability](../../docs/tasks.md#opaque-bearer-input) added in revision `d117ab5`. Paired handlers differ in how they use public storage and the opaque name. The negative member must report E82 for direct output, nested copying, indexing, arithmetic, procedure calls, branching or error handling involving the opaque value. The legal member builds a request prefix, attempts release without an authenticated connection, handles the denial and emits an independently predicted public value. Unexpected release reaches exit 99.

The compiler emits network task modules. The runner embeds each one in the unmodified production network host with [x86-64](offline-x86_64.s) or [AArch64](offline-aarch64.s) test-only definitions. Signal setup and idle cleanup are inert. Reaching a transport, file output adapter or timer exits 125. The host itself runs the initial authorization check. No socket, accepted credential or real TLS connection is involved. The receipt links the exact compiled module bytes to their position in the final executable.

The harness supplies synthetic streams of length 0, 1, 1,024 and 1,025. Denial precedes reading them. This checks output behavior at the denied boundary. Valid TLS release and token parsing need the separate [bearer tests](../../tests/bearer.py). Kern has no general container reflection, default debug formatter, sanctioned redacted view or general secret serialization API. The tests cover the supported representation and output paths only. They do not prove full information flow, memory erasure, side-channel protection or LAW-021 and LAW-022.

## Observations

The generator reads the authenticated public catalog and binds each recipe to its source and template digest. Expected values come from the [language rules](../../docs/language.md), [task semantics](../../docs/tasks.md), explicit Linux errors and small Python integer, array and control-flow evaluators. Byte strings in a recipe use a one-to-one Latin-1 mapping. Trace streams are hex except for opaque-input executions. Those compare all three streams in memory and omit their bytes from logs even on a mismatch or timeout. The runner records the synthetic input length and process status.

Every build starts with an existing output and uses a fresh private directory. Compiler rejection must preserve the output bytes and produce the expected structured error. Successful artifacts must be native executables for the requested target. The runner checks exact exit status and both streams. A timeout, signal mismatch, missing tool, changed environment or unexpected rejection returns nonzero. Per-case errors retain the trace and execution continues. A complete receipt ends with a summary and the SHA-256 of all preceding JSON lines including newlines. An incomplete receipt cannot support replay.

These controls give counterexamples when an implementation disagrees with a public rule. Matching a finite set cannot prove compiler soundness or the full memory, authority or verification requirements.
