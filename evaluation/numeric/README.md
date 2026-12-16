# BS-NUM public numerical controls

The [16 catalog templates](../catalog/benchmark_suites.json) expand to 856,573 public input rows, plus 16 single-process arithmetic probes. [fixtures.json](fixtures.json) binds the generator, independent reference, catalog rows, input bytes and expected output bytes by SHA-256. These choices are proposed development fixtures. M0 approval, withheld cases and scored runs remain open.

## Run

Use Python 3.10 or newer from the repository root.

```sh
python3 -B -m evaluation.numeric
python3 -B -m evaluation.numeric --inventory | cmp - evaluation/numeric/fixtures.json
make metallang metallang-cross
python3 -B -m unittest discover -s evaluation/numeric -v
python3 -B -m evaluation.numeric --kern ./metallang-cross --supported
python3 -B -m evaluation.numeric --kern ./metallang-cross --supported --target aarch64 --emulate
```

The first command checks all fixture digests. The sensor example requires Z3. The [offline package](../../packaging/README.md) describes the pinned solver. The second candidate command explicitly requests QEMU. Omit `--emulate` only for a matching Linux host that can also execute the selected compiler. A cross-compiled image running under QEMU provides supplemental functional feedback.

The default candidate run below covers all 16 templates. Exit 3 indicates missing template support. The current compiler can run every public template. A mismatched reply or a failed execution takes priority and exits 1. Invalid selections, setup errors and stale fixture digests exit 2. Exit 0 indicates completion of the requested development checks. Every report retains `acceptance_status=NOT_RUN`. The supported-only option explicitly lists the omitted IDs.

```sh
python3 -B -m evaluation.numeric --kern ./metallang-cross
python3 -B -m evaluation.numeric --case BS-NUM-0008 --kern ./metallang --save replies
python3 -B -m evaluation.numeric --case BS-NUM-0008 --check replies
python3 -B -m evaluation.numeric --case BS-NUM-0013 --emit vectors
```

Use new directories for `--save` and `--emit`. The latter writes `<id>.in` and `<id>.expected`. For a separately reviewed adapter supply only the inputs, collect one `<id>.out` file per selected template in a separate directory and use `--check`. This checks exact aggregate bytes. The direct i64 probes, process status and stderr checks require the candidate runner. An external comparison cannot establish which program produced the bytes. The CLI accepts repeated `--case` selections.

## Optimized tasks

The [x86-64](pool-x86_64.json) and [emulated AArch64](pool-aarch64-qemu.json) runs with worker pools reproduced the numerical images and all 856,573 replies per target.

After adding list induction the [x86-64](seq-x86_64.json) and [emulated AArch64](seq-aarch64-qemu.json) runs preserved the numerical executables and all 856,573 replies per target.

With argument scanning enabled the [x86-64](scan-x86_64.json) and [emulated AArch64](scan-aarch64-qemu.json) runs preserved the numerical executables and all 856,573 replies per target.

The [x86-64](induction-x86_64.json) and [emulated AArch64](induction-aarch64-qemu.json) runs after adding natural induction matched every prior executable and all 856,573 replies on each target.

The loop check revision matched all 856,573 replies on [x86-64](stream-x86_64.json) and [emulated AArch64](stream-aarch64-qemu.json) separately. Both executable hashes match the checked SIMD revision.

The [x86-64](vector-x86_64.json) and [emulated AArch64](vector-aarch64-qemu.json) reruns with the checked SIMD compiler matched the prior optimized executable hashes and all 856,573 replies on each target.

The optimized [x86-64](optimized-x86_64.json) and [emulated AArch64](optimized-aarch64-qemu.json) runs matched all 856,573 public rows on each target. Add `--opt` to either `--kern` command to repeat them. The flag applies to the 15 task templates. The sensor example remains a pure verified program. [Replay checks](test_numeric.py) compare each reply digest, input, probe and setting with the preceding run, allowing the recorded compiler and harness changes and the new task flag and executable digests. The [previous harness](history/rotation) remains available for the earlier records.

The cached search [x86-64](lanes-x86_64.json) and [emulated AArch64](lanes-aarch64-qemu.json) runs reproduced the direct lookup revision's numerical executables, all 856,573 public replies and all 16 probes on each target. Only the compiler identity changed in each report.

The direct lookup [x86-64](probe-x86_64.json) and [emulated AArch64](probe-aarch64-qemu.json) runs match every reply from the [preceding host](gather-x86_64.json) and [emulated](gather-aarch64-qemu.json) runs. On AArch64, the [hexadecimal writer](floating.kn) now uses a single logical right shift by four. Its executable shrank from 5,228 to 5,204 bytes. Cases 0009 through 0014 share that executable. Replay pins both digests and requires every other executable to match byte for byte.

## Inputs and oracles

All files are ASCII. A single space separates fields and LF ends every row. Decimal values are canonical with no leading plus or redundant zero. Each main reply contains one value or error word followed by LF per input row, excluding the two-field header where present. The [generator](generate.py) never calls the [reference](oracle.py) or compiler. The reference uses Python mathematical integers and exact rational numbers.

### 0001 to 0008, checked integers

The first line gives width and a sign flag, 0 for unsigned or 1 for signed two's complement. Each following line contains an operation number, first operand and, except for operation 7, second operand. Operands belong to the declared domain. An unrepresentable arithmetic result is `overflow`. No operation silently wraps or saturates.

| Number | Operation | Meaning |
| --- | --- | --- |
| 1 | add | Mathematical sum |
| 2 | sub | First operand minus second |
| 3 | mul | Mathematical product |
| 4 | div | Quotient truncated toward zero, or `zero` for divisor zero |
| 5 | shl | Multiply by 2 raised to the count, checking the final range |
| 6 | shr | Divide by 2 raised to the count, rounding toward negative infinity |
| 7 | cast | Change signedness at fixed width, retaining the value or returning `cast` |

Both shifts return `shift` for a negative count or count at least the width. For each 8-bit domain all 65,536 ordered pairs receive all six binary operations, and all 256 values receive the cast. Larger domains use a Cartesian product of boundaries and deterministic SHAKE256 words with catalog seed 6601. [integer_inputs](generate.py) specifies the exact byte stream, little-endian decoding, edge neighborhoods, additional valid shift counts, deduplication and ordering. Each distinct operand receives a cast.

The [Metal Lang workload](numeric.kn) uses checked i64 `shl` and `shr` instructions on both targets. It checks the declared count domain first. For left shifts it divides the endpoints by the power of two to detect domain overflow before executing the operation. Every lower endpoint is zero or a negative power of two divisible by the scale. The reference bytes and fixture digests are unchanged. The [shift checks](../../tests/shifts.py) exercise the runtime guards directly and replay the [signed arithmetic model](../../proofs/Shifts.lean). Narrow domains and casts still use explicit i64 guards. The unsigned 64-bit template now uses [native u64 arithmetic](../../docs/tasks.md#unsigned-words). It parses positive magnitudes as unsigned words and prints them directly. It guards the operation before computing it so that the batch can report an error word and continue. Signed and unsigned 64-bit casts now use the compiler's value-preserving conversions. The separate [instruction and rejection checks](../../tests/unsigned.py) run unguarded dynamic calculations, compare exact decimal and binary output, and replay [12 bit-vector theorems](../../proofs/Unsigned.lean). The unsigned type is currently confined to the task language.

For signed 64-bit arithmetic, a separate `0 1` header selects one unguarded operation per process. The locked probes pair valid arithmetic with overflow and division errors. Each failure must exit 2 with empty stdout and the exact task diagnostic in the inventory. This generic runtime message cannot identify which arithmetic error occurred. The primary workload distinguishes errors in its explicit guards.

### 0009 to 0014, floating point

The [floating task](floating.kn) decodes the input bits, computes directly in the requested [task type](../../docs/tasks.md#floating-point) and writes the result bits. The public references cover NaNs, infinities, subnormals, signed zero, rounding and large/small cancellation. Each record contains 32 or 64, an operation and its input bit patterns. The patterns and reply are zero-padded lowercase hexadecimal, most significant digit first. Operations are `add`, `mul`, `div` or `seq`. The last evaluates `(a+b)+c` with a separate rounding after each addition.

The reference decodes finite binary32 and binary64 values exactly. It rounds to nearest with ties to even, retains gradual underflow, handles signed zeros, rounds overflow to the appropriate infinity, and maps every NaN result to the positive quiet NaN with only the quiet bit set in the fraction. No contraction or reassociation is permitted. The equality tolerance is zero bits. Exception flags and NaN payload preservation remain outside these fixtures.

[Floating diagnostics](metrics.py) retain per-row absolute error relative to the unrounded final operation, exact relative error divided by the magnitude of a nonzero reference and ULP distance from the rounded result. Distances count adjacent finite encodings with the two zero values at the same rank. Zero signs still matter to bitwise equality. Undefined errors are null. Special-value agreement counts rows with at least one nonnormal input or output in the reference. These diagnostics cover the numerical meanings in MET-NUM-002 through 005 for both candidate and external replies. Across 388 public rows, including 324 special-value rows, both targets matched the rounded bits. Zero bit differences still allow rounding error relative to the exact rational operation.

### 0015, rare sensor values

The first field labels a row as normal, valid rare or injected. Only the four remaining signed integers go to [the shipped detector](../../examples/anomaly.kn) as command-line arguments. A public seed of 6602 generates 1,024 background measurements. The fixed tail adds eight valid extreme readings and eleven injected errors. The oracle sorts the three baseline values and their absolute deviations separately. Return -1 for any out-of-range i32 value, 1 for an absolute deviation strictly greater than three median absolute deviations, otherwise 0.

For the illustrative MET-NUM-007 and 008 denominators, any nonzero result is a rejection. The public policy flags 4 of 8 valid rare values and accepts 2 of 11 injected errors. These are fixture-specific detector outcomes. Agreement with the programmed rule establishes neither sound anomaly detection nor a population error rate.

### 0016, clock rollback

After header `0 0`, each row gives 8, old and new wall readings, initial and current monotonic readings and a timeout. All readings use the same integer ticks. Negative monotonic readings, a negative timeout or monotonic rollback return `clock`. Otherwise bit 1 records wall rollback and bit 0 records elapsed time greater than or equal to the timeout. The oracle compares the current tick with an unbounded sum. The workload subtracts before comparison. This checks synthetic readings without changing a system clock or exercising the network stack.

## Evidence boundaries

The loop rotation compiler changed the image digests for templates 1 through 8 and 16. All 856,573 replies per target still matched, including exact output digests for each template on [x86-64](rotation-x86_64.json) and [emulated AArch64](rotation-aarch64-qemu.json).

The integer layout compiler retained all 856,573 results and program hashes per target on [x86-64](layouts-x86_64.json) and [emulated AArch64](layouts-aarch64-qemu.json).

With the session-capable compiler, standalone [x86-64](session-x86_64.json) and [emulated AArch64](session-aarch64-qemu.json) builds retained the preceding image hashes and results on all 856,573 checks per target.

The conditional proof compiler produced [x86-64](axioms-x86_64.json) and [emulated AArch64](axioms-aarch64-qemu.json) reports with the same image hashes and numerical results as the preceding run.

After register preservation across calls the [x86-64](calls-x86_64.json) and [emulated AArch64](calls-aarch64-qemu.json) receipts still agree on all 856,573 numerical checks per target. The only change to each preceding report was the compiler hash.

With register reuse the [local x86-64 receipt](registers-x86_64.json) and [emulated AArch64 receipt](registers-aarch64-qemu.json) each record 856,573 matching replies across all 16 templates, plus all 16 direct probes. All 16 results match the earlier [x86-64](scalars-x86_64.json) and [emulated AArch64](scalars-aarch64-qemu.json) controls. The [additional differential tests](../../tests/floating.py) exercise subtraction, square root, comparisons, format changes, exact integer casts and rejection paths independently of the catalog workload. They include five conversions for each of 1,937 integer inputs. In 66 of those inputs direct conversion to binary32 differs from conversion through binary64. Both targets matched the rational reference for both expressions. The [Lean model](../../proofs/TaskScalars.lean) proves the fixed-spacing rounding identities for the upper half of the u64 range and includes a counterexample to intermediate binary64 rounding.

The [previous x86-64 receipt](words-x86_64.json) and [QEMU receipt](words-aarch64-qemu.json) each record 856,185 matching replies across ten templates plus all 16 direct probes. The [earlier host](development-x86_64.json) and [emulated](development-aarch64-qemu.json) runs cover 847,208 rows. All nine previously supported output digests stayed identical. The additional 8,977 rows come from BS-NUM-0007. The six floating-point cases add the last 388 rows.

The reports include compiler, source, executable, harness and fixture digests. Available solver hashes describe candidates for the compiler's lookup. Provider execution was untraced. A successful row count is a finite diagnostic for MET-NUM-001 where applicable. No confidence bounds, scaling exponent (MET-NUM-006), matched baseline, native H2 evidence, dedicated hardware qualification, proof or acceptance authority follows from these controls.
