# Recovery of records and kept words

[Recovery.lean](Recovery.lean) checks two distinct recovery mechanisms. One is the public four-copy [K1 fixture](../evaluation/faults/records.py). The other is the three-word vote emitted when Metal Lang reads a `keep` binding. The runner [recovery_proofs.py](../tests/recovery_proofs.py) connects each model to concrete observations. Acceptance for LAW-023, LAW-024 and RES-005 remains `NOT_RUN`.

## Reproduce

Use x86-64 Linux with Python 3.11 or newer, GNU as and ld, Clang with an AArch64 backend, ld.lld, `qemu-aarch64-static`, and Lean 4.34.0 with its bundled `leanchecker`. The development run used Lean revision `293d5d0c0c3f3dded4688b3ccd6a33939ac5102b`. No solver is required.

```sh
make metallang metallang-cross
python3 -B tests/recovery_proofs.py > build/recovery.json
```

Add `--quick` to omit both exhaustive record campaigns. To require the original v0.1 law text, supply `--contract /path/to/formal_laws.md`. The default checks the extracted contract if present. Otherwise `bindings.original_checked` is false and the receipt lists only the expected contract and section digests.

The runner compiles [Resilience.lean](Resilience.lean) and the recovery model in a temporary directory, checks 27 axiom inventories and replays both modules with `leanchecker`. The permitted axioms are `propext`, `Quot.sound` and `Classical.choice`. Lowering the quorum threshold to two must break the proof. Separate modules containing the actual emitted instruction bytes are checked and replayed for each target. The JSON receipt includes proof and fixture digests, selected compiler source sites, tool and executable identities, observation hashes and the counts below. Digests assume a trusted checkout and collision resistance.

## K1 record

Each test file contains four equal-size chunks. A chunk starts with `K1`, then a two-byte little-endian payload length and the payload. In the Python generator the total width is divisible by four and ranges from 16 through 4096 bytes. SHAKE128 of `public-v1` supplies deterministic payload bytes. The validity check reads only the tag and length. It provides no authentication.

| LAW-024 term | Record contract |
| --- | --- |
| A and I | Before damage all four chunks equal the same valid byte sequence `x`. The caller knows the record width, supplies one aligned partition into four chunks and has exclusive access to the record interval. |
| F | At most one arbitrary chunk changes before the read. With exactly two originals left, the stronger safety result is refusal. |
| C | One complete read requires no write on healthy input. Repair attempts one replacement of the record interval. A short write commits only its reported prefix. An injected write error commits nothing. |
| Q | Success returns exactly the payload of `x` and leaves four copies of `x`. A successful repair has written the complete replacement. |

`header_iff` checks the format. `candidate_iff` proves that a candidate exists exactly when some byte sequence occurs at least three times. Such a sequence is the unique mode, so ties in Python's `Counter.most_common` cannot yield an accepted result. `law023_record` orders the modeled detection event before refusal or repair for any failed read or any record other than four identical well-formed chunks. Events describe internal control flow. The Python consumer exposes a detection flag on return or raises an exception.

`law024_record` quantifies over all chunks, read and write replies, and payloads. If at least two copies of the original remain, any success has the stated postcondition. `two_disagree` excludes success with exactly two originals. `one_bit_exact` derives the affected chunk from an arbitrary in-bounds bit index across the full encoded record. The operation XORs byte `bit / 8` with `1 << (bit % 8)`. The proof shows that exactly three originals remain and full transfers restore every byte.

`reported_read_error`, `repair_error_preserved` and `repair_short_commits_prefix` distinguish error returns from partial progress. The fixture requires one full transfer per operation. A short transfer is terminal here. For a short write of `n` bytes with `0 <= n < width`, the post-state concatenates the replacement prefix with the old suffix. The consumer reports a short repair without returning a payload. The observer measures the committed count and reads the file back. Callers cannot obtain that count from the exception alone. The error case assumes failure before any writes. The model makes no rollback, crash durability or atomicity guarantee.

`triple_forgery` proves a limit. Three matching, well-formed wrong chunks cause the fourth to be replaced by the wrong value. Four matching valid wrong chunks appear healthy. The runner checks both cases outside the declared fault set.

### Public record controls

An external Lean interpreter bridge evaluates the checked definitions on 122 cases at widths 64 and 4096. A Python adapter runs the original consumer code object with an isolated I/O provider. It injects EIO before the operation or requests a shorter real transfer on a temporary file. The runner compares payload bytes, failure category or detection flag, committed count and final file contents. This is a finite comparison with the Python implementation. The theorem quantifies over the Lean transition.

Separately, the unchanged [campaign](../evaluation/faults/campaign.py) enumerates the public injections. These are external development controls. They exercise no Metal Lang implementation of K1.

| Profile | Record bytes | Healthy correct | Injections | Original restored | Detected refusal |
| --- | --- | --- | --- | --- | --- |
| FLT-001 | 64 and 4096 | 2/2 | 33,280 single bits | 33,280 | 0 |
| FLT-002 | 64 | 1/1 | 130,816 distinct pairs | 32,512 | 98,304 |

The accepted pairs changed one chunk. Every pair touching two chunks was refused. No silent wrong success occurred inside these two finite campaigns. Their digests and counts are separate from the mathematical argument and the deliberate counterexamples.

## Metal Lang vote

The test program is `fn main(x) = { keep v=x; v }`. [The binding code](../src/bindings.s) initializes the local, then emits [recover_word](../src/redundancy.s) or [op_VOTE](../native/aarch64/templates.s) for its read.

| LAW-024 term | Kept-word contract |
| --- | --- |
| A and I | Three consecutive, distinct, writable 64-bit slots hold the same word `x`. The address is eight-byte aligned and remains stable in `rdx` on x86-64 or `x2` on AArch64. |
| F | Before the loads, any one of the three words may change arbitrarily. All subsequent loads, comparisons, control transfers and stores work correctly, with no competing writer. |
| C | x86-64 writes at most one slot, at offset 0, 8 or 16. AArch64 writes all three on every successful path. Pairwise distinct inputs take exit 66 without a vote result or stores. |
| Q | Success returns the original word in `rax` or `x0` and all three slots contain that word. |

`refines_recover` relates both target transitions to `Kern.recover`. `law023_no_pair` checks the failure path. `law024_vote` proves restoration for every 64-bit original, replacement and placement. `arm_masking` identifies a distinction between detection and correction. When the first two words agree, the Arm code overwrites the third without comparing it. Only the x86 code compares that third word. A mismatch in the model describes an executed comparison, with no persistent telemetry. `correlated_vote` shows that two equal wrong words can replace the original.

### Instruction and execution evidence

The runner checks the ELF architecture, the bytes that initialize and address the replicas, and one exact occurrence of the vote fragment. The x86-64 slice is file interval `[222,287)`. The AArch64 slice is `[248,312)`. Lean's `decoded_layout` proves that a bounded forward decoder extracts the expected comparison tree from each encoding. It computes branch destinations from displacements and tracks the exit argument and syscall number. `byte_refinement` proves that executing each decoded tree gives the complete vote transition for arbitrary input words and initial data registers. `binding` limits recognition to the exact reviewed encoding. Each replay proves equality for the extracted bytes and checks that changing a branch, store or exit status breaks the layout. Mutated bytes are never executed.

The runner compares native and cross-compiler x86 output, executes four complete healthy programs per target, and embeds each emitted slice unchanged in a probe with adjacent canaries. Each probe sees 215 inputs, including all 192 single-bit flips of one replicated word, arbitrary word faults, no-pair failures and correlated wrong majorities. It checks exit status and output, including restored slots and canaries on success. The separate [x86 controls](../tests/faults.s) exercise statuses 0, 66 and 67. Arm execution uses QEMU and supplies no native hardware measurements.

### Checking a vote against the original

The second subject is `fn main(x)={keep v=x; watch v==x; v}`. The runner builds it with `--order --no-solver`. The first read votes and repairs, the watch compares the returned word with the caller’s input, and the last read votes again. A failed comparison stops execution **after** repair. It leaves the changed slots in memory.

* `watch_exact` shows that the emitted check continues only for a full 64-bit value of one. Zero and every other word cause exit 67.
* `guard_exact` checks the equality comparison and conversion to a Boolean immediately before the watch. The decoder models the x86-64 SETE and MOVZX pair as one operation and the Arm CSET as one operation.
* `checked_vote` and `checked_refusal` compose both reads and the guard. No pair gives exit 66. A wrong majority gives exit 67 when the original is intact.
* `guarded_success` quantifies over all three stored words, both targets and every input and output word. The composed read succeeds with a given result exactly when that result equals the reference and at least two initial slots equal that reference.

The fixed x86-64 fragment spans file offsets [222,400), with equality at 299 and watch at 308. The AArch64 fragment spans [248,440), with equality at 336 and watch at 344. Both votes must be byte-identical to the first subject. Lean checks the observed equality and watch bytes and rejects changes to the equality operation, full-word comparison, branch and exit status. The complete slices are digest-checked and executed unchanged. The proof assumes the intervening stack moves and address calculations supply the intended arguments and that no new fault occurs during execution.

On each target the runner checks four healthy whole programs, 409 guarded reads and 66 watch inputs. The guarded cases include the original 215 inputs, all 192 choices of a bit and a pair of replicas with that same bit flipped, a damaged reference alone, and a reference damaged to match the wrong pair. That final case returns a wrong value as expected. The standalone watch cases include one, each single-bit mutation of one and the all-ones word.

## Remaining trust and gaps

The model assumes the reviewed instruction meanings, memory layout, Linux syscall behavior, stable loaded bytes, trusted toolchain and working host. The decoder handles only instructions and forward branches used here. The postconditions abstract away registers and flags irrelevant to voting, bus transactions, interrupts and store tearing. No theorem establishes correctness of the compiler, loader, I/O system or emulator. The harness, Python execution and Lean interpreter bridge are trusted for finite observations only.

The remaining LAW-023 work includes shipped filesystem and transport error paths, framing, deadlines, limits, cache evidence where applicable, partial output and secret handling. LAW-024 still requires evidence for each advertised retry, rebuild, resume and commit behavior of shipped programs. This work leaves acceptance, independent evaluation and the other fault campaigns open.
