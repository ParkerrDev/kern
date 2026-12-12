# Public language controls

These 602 development instances exercise 15 of the 24 BS-CONFORM families. Each family has 20 positive and 20 negative programs or input scenarios, except error handling with 21 of each. In total 301 positive and 55 negative cases execute. The other 246 require a specific compiler rejection. The run also compares 20 proof-bearing images to separately compiled proof-free programs.

All recipes, seeds and observations here are public. This harness has no acceptance authority. Every catalog status remains `NOT_RUN`. A separate evaluator must supply the withheld share of at least 20% and govern any scored evaluation. No private fixtures or access paths are used here.

## Reproduce

Use Python 3.10 or newer on Linux from the repository root. The harness uses the standard library. Build the compiler and install its solver before collecting observations.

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

Export collects compiler observations only, including the rejection and erasure checks. Replay checks the build log, local recipe selection, harness digests and image bytes before executing all 356 runnable cases in 776 invocations. It records the build log digest. Adding `--emulate` to replay is a supplemental check on x86-64. Never execute an untrusted compiler or an untrusted bundle. SHA-256 detects changed contents relative to a trusted digest. The logs have no signatures or sandbox.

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

The nine gaps are alias permissions, shifts, exhaustive matching, foreign layouts, axiom management, proof cache invalidation, concurrency, secret logging and nondeterminism. `inventory` gives their catalog IDs and reasons. Rejecting unknown syntax does not count as a semantic check.

## Observations

The generator reads the authenticated public catalog and binds each recipe to its source and template digest. Expected values come from the [language rules](../../docs/language.md), [task semantics](../../docs/tasks.md), explicit Linux errors and small Python integer, array and control-flow evaluators. Byte strings in a recipe use a one-to-one Latin-1 mapping. Trace streams are hex.

Every build starts with an existing output and uses a fresh private directory. Compiler rejection must preserve the output bytes and produce the expected structured error. Successful artifacts must be native executables for the requested target. The runner checks exact exit status and both streams. A timeout, signal mismatch, missing tool, changed environment or unexpected rejection returns nonzero. Per-case errors retain the trace and execution continues. A complete receipt ends with a summary and the SHA-256 of all preceding JSON lines including newlines. An incomplete receipt cannot support replay.

These controls give counterexamples when an implementation disagrees with a public rule. Matching a finite set cannot prove compiler soundness or the full memory, authority or verification requirements.
