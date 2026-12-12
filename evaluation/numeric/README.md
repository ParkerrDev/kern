# BS-NUM public numerical controls

The [16 catalog templates](../catalog/benchmark_suites.json) expand to 856,573 public input rows, plus 16 single-process arithmetic probes. [fixtures.json](fixtures.json) binds the generator, independent reference, catalog rows, input bytes and expected output bytes by SHA-256. These choices are proposed development fixtures. M0 approval, withheld cases and scored runs remain open.

## Run

Use Python 3.10 or newer from the repository root.

```sh
python3 -B -m evaluation.numeric
python3 -B -m evaluation.numeric --inventory | cmp - evaluation/numeric/fixtures.json
make kern kern-cross
python3 -B -m unittest discover -s evaluation/numeric -v
python3 -B -m evaluation.numeric --kern ./kern-cross --supported
python3 -B -m evaluation.numeric --kern ./kern-cross --supported --target aarch64 --emulate
```

The first command checks all fixture digests. The sensor example requires Z3. The [offline package](../../packaging/README.md) describes the pinned solver. The second candidate command explicitly requests QEMU. Omit `--emulate` only for a matching Linux host that can also execute the selected compiler. A cross-compiled image running under QEMU provides supplemental functional feedback.

The default candidate run below covers all 16 templates and exits **3** because seven lack Kern support. A mismatched reply or a failed execution takes priority and exits 1. Invalid selections, setup errors and stale fixture digests exit 2. Exit 0 indicates completion of the requested development checks. Every report retains `acceptance_status=NOT_RUN`. The supported-only option explicitly lists the omitted IDs.

```sh
python3 -B -m evaluation.numeric --kern ./kern-cross
python3 -B -m evaluation.numeric --case BS-NUM-0008 --kern ./kern --save replies
python3 -B -m evaluation.numeric --case BS-NUM-0008 --check replies
python3 -B -m evaluation.numeric --case BS-NUM-0013 --emit vectors
```

Use new directories for `--save` and `--emit`. The latter writes `<id>.in` and `<id>.expected`. For a separately reviewed adapter supply only the inputs, collect one `<id>.out` file per selected template in a separate directory and use `--check`. This checks exact aggregate bytes. The direct i64 probes, process status and stderr checks require the candidate runner. An external comparison cannot establish which program produced the bytes. The CLI accepts repeated `--case` selections.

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

The [Kern workload](numeric.kn) computes with signed i64 operations, explicit narrowing guards, repeated doubling or halving and checked conversion ranges. The results exercise these algorithms. Narrow native arithmetic and shift or cast instructions have no dedicated language primitive here. Full unsigned 64-bit arithmetic is **BLOCKED** because Kern cannot represent every input or output. Restricting it to smaller values would change the case.

For signed 64-bit arithmetic, a separate `0 1` header selects one unguarded operation per process. The locked probes pair valid arithmetic with overflow and division errors. Each failure must exit 2 with empty stdout and the exact task diagnostic in the inventory. This generic runtime message cannot identify which arithmetic error occurred. The primary workload distinguishes errors in its explicit guards.

### 0009 to 0014, floating point

All six templates are **BLOCKED** for Kern. The public references cover NaNs, infinities, subnormals, signed zero, rounding and large/small cancellation. Each record contains 32 or 64, an operation and its input bit patterns. The patterns and reply are zero-padded lowercase hexadecimal, most significant digit first. Operations are `add`, `mul`, `div` or `seq`. The last evaluates `(a+b)+c` with a separate rounding after each addition.

The reference decodes finite binary32 and binary64 values exactly. It rounds to nearest with ties to even, retains gradual underflow, handles signed zeros, rounds overflow to the appropriate infinity, and maps every NaN result to the positive quiet NaN with only the quiet bit set in the fraction. No contraction or reassociation is permitted. The equality tolerance is zero bits. Exception flags and NaN payload preservation remain outside these fixtures.

[External floating diagnostics](metrics.py) retain per-row absolute error relative to the unrounded final operation, exact relative error divided by the magnitude of a nonzero reference and ULP distance from the rounded result. Distances count adjacent finite encodings with the two zero values at the same rank. Zero signs still matter to bitwise equality. Undefined errors are null. Special-value agreement counts rows with at least one nonnormal input or output in the reference. These diagnostics cover the numerical meanings in MET-NUM-002 through 005 when externally supplied. There are no candidate floating measurements.

### 0015, rare sensor values

The first field labels a row as normal, valid rare or injected. Only the four remaining signed integers go to [the shipped detector](../../examples/anomaly.kn) as command-line arguments. A public seed of 6602 generates 1,024 background measurements. The fixed tail adds eight valid extreme readings and eleven injected errors. The oracle sorts the three baseline values and their absolute deviations separately. Return -1 for any out-of-range i32 value, 1 for an absolute deviation strictly greater than three median absolute deviations, otherwise 0.

For the illustrative MET-NUM-007 and 008 denominators, any nonzero result is a rejection. The public policy flags 4 of 8 valid rare values and accepts 2 of 11 injected errors. These are fixture-specific detector outcomes. Agreement with the programmed rule establishes neither sound anomaly detection nor a population error rate.

### 0016, clock rollback

After header `0 0`, each row gives 8, old and new wall readings, initial and current monotonic readings and a timeout. All readings use the same integer ticks. Negative monotonic readings, a negative timeout or monotonic rollback return `clock`. Otherwise bit 1 records wall rollback and bit 0 records elapsed time greater than or equal to the timeout. The oracle compares the current tick with an unbounded sum. The workload subtracts before comparison. This checks synthetic readings without changing a system clock or exercising the network stack.

## Evidence boundaries

The [local x86-64 receipt](development-x86_64.json) and [emulated AArch64 receipt](development-aarch64-qemu.json) each record 847,208 matching reply rows from nine templates and all 16 direct probes. They include compiler, source, executable, harness and fixture digests. Available solver hashes describe candidates for the compiler's lookup. Provider execution was untraced. A successful row count is a finite diagnostic for MET-NUM-001 where applicable. No confidence bounds, scaling exponent (MET-NUM-006), matched baseline, native H2 evidence, dedicated hardware qualification, proof or acceptance authority follows from these controls.
