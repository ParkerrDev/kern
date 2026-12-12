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

The results apply only to the displayed mathematical models. For example, PT-022 assumes disjointness and says nothing about a hardware memory model. PT-024 assumes an atomic publication step and loss of unpublished state on a crash. It does not establish filesystem durability. None of these checks certifies Kern code, an emitted image or a benchmark result. All catalog statuses remain `NOT_RUN` pending independent preregistration and implementation binding.
