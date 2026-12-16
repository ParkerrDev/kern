# Carrying edit-distance row state

Each program splits each argument at half its byte length, rounds the split
down, computes Levenshtein distance between the halves and prints the sum.
The field C and Go controls and compact Metal control all read the left
neighbor from the row. The held versions keep it in a local, reuse the
diagonal variable for the new cell, load the left byte once per row and
compute the right offset from a loop-invariant base. These changes were
selected together after local Metal pilots on the same workload.

| Program | Full source tokens | Executable bytes | 256 inputs | 4,096 inputs |
| --- | ---: | ---: | ---: | ---: |
| Metal table | 285 | 1,764 | 2.762 / 2.743 | 2.138 / 2.113 |
| Metal held | 284 | 1,705 | 2.209 / 2.185 | 1.658 / 1.649 |
| C table | 294 | 16,112 | 1.941 / 1.917 | 0.881 / 0.880 |
| C held | 294 | 16,112 | 1.977 / 1.898 | 0.874 / 0.871 |
| Go table | 247 | 2,393,209 | 4.459 / 4.419 | 2.540 / 2.565 |
| Go held | 248 | 2,393,273 | 3.285 / 3.143 | 1.415 / 1.402 |

Times are median wall microseconds per argument including launch and I/O,
in session order. Tokens use o200k_base over the whole formatted file.
They exclude development effort. File sizes exclude dynamic dependencies.
Neither build time nor standalone startup was measured here.

Metal held took less time in all 12 paired blocks at each size in each
session. At 256 inputs the median held/table ratios were 0.809 and 0.799
(second through eleventh observations 0.767 to 0.855 and 0.786 to 0.843).
At 4,096 they were 0.776 and 0.779 (0.760 to 0.796 and 0.765 to 0.800).
GCC led at both sizes. Go benefited more and beat Metal at 4,096.
Both sessions recorded CPU pressure, throttling and I/O pressure.
These ranges describe repeated launches on one host. This single-task
study has no independent holdout or acceptance verdict.

## What changed in the loop

In the GCC table executable the inner loop at 0x1340 carries the previous
result in rax and compares against r9b. GCC already avoids the two reads.
Metal held uses setne at file offset 0x353 and conditional moves at 0x375
and 0x389. The table read and write still check the same column at 0x321
and 0x397. An exploratory rewrite testing old < diag and prev < diag
before adding one emitted two branches instead and was slower. The six
timed programs retain the original comparisons.

At row i the first diagonal is i minus one and the left boundary is i.
The next diagonal is the saved old cell. The stored column zero can be
omitted because a nonempty row implies positive width. Empty input
returns the initialized zero. For a zero half the signed base is negative
and the loop never reads it. The Lean model in proofs/RowState.lean
proves the carried recurrence for arbitrary rows, its boundary step and
the byte offset bounds. It models mathematical cells and assumes the same
old cells and mismatch costs. It does not verify whole executables.

## Replay

Use the compiler at c5b2a376, Linux x86-64, GCC 16.2.1, Go 1.26.11,
tiktoken 0.14.0 and the repository Lean toolchain. Choose an available
core and fresh output paths. From the repository root run

```sh
make metal
python3 -m unittest evaluation.diagonal.test_rows evaluation.centers.test_centers
python3 -m evaluation.diagonal.check
python3 -m evaluation.diagonal.summary
nice -n 15 python3 -m evaluation.diagonal.run --cpu 10 --session 1 build/held1.json
nice -n 15 python3 -m evaluation.diagonal.run --cpu 10 --session 2 build/held2.json
```

Each executable checks an empty launch, 40 single fixtures, grouped
totals for all binary strings through length ten and four long inputs.
The separate Metal check also verifies individual replies and rejection
at 257 bytes. The comparison domain ends at 256 bytes. Each size uses
the field inputs, one discarded warmup and two six-block cycles balancing
position and ordered neighbors. Every timed output must match. The raw
reports retain warmups, counters, hashes and observation gaps. Keep
detailed host traces private. The original field records stay separate.

## Subtract the column number

The column programs store D(i,j) minus j. The initial row becomes all
zeros. The left candidate no longer needs an increment. The diagonal
drops by one on a match and stays unchanged on a mismatch. The upper
candidate still adds one. Adding the width to the last cell recovers
the answer. This works for an empty argument and for either split parity.
In the optimized x86-64 Metal inner loop, both minima use conditional
moves. The previous left increment and overflow branch disappear.
The match adjustment now includes a negation. Index checks remain.

The following medians compare fresh builds of both forms at 51971645.
Each pair gives sessions 1 and 2. Build, empty launch and one argument
are microseconds per command. The last two columns are microseconds per
argument including launch. Each command writes a single total.

| Program | Tokens | Bytes | Build | Empty | One | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Metal held | 284 | 1692 | 249 / 242 | 154 / 133 | 152 / 134 | 2.621 / 2.157 | 1.786 / 1.601 |
| Metal column | 277 | 1689 | 236 / 232 | 155 / 138 | 149 / 137 | 2.374 / 1.993 | 1.626 / 1.430 |
| C held | 294 | 16112 | 33881 / 30906 | 301 / 266 | 286 / 258 | 2.115 / 1.952 | 1.014 / 0.893 |
| C column | 287 | 16160 | 31106 / 28960 | 306 / 258 | 288 / 261 | 2.086 / 1.866 | 0.994 / 0.882 |
| Go held | 248 | 2393273 | 86078 / 85097 | 590 / 488 | 537 / 462 | 3.934 / 3.163 | 1.621 / 1.422 |
| Go column | 241 | 2393305 | 84852 / 82603 | 580 / 489 | 552 / 461 | 3.584 / 3.151 | 1.560 / 1.357 |

Metal column beat Metal held in all 12 paired blocks per size per session.
Median paired time ratios at 256 were 0.926 and 0.922 (second through
eleventh 0.881 to 0.988 and 0.822 to 0.956). At 4,096 they were 0.908
and 0.891 (0.891 to 0.937 and 0.876 to 0.921). GCC column won all 48
batch comparisons against Metal column. Go column won 22 of 24 at 4,096.
The 277 tokens cover the entire formatted Metal program, ten below C
and 36 above Go. These counts exclude the effort to produce the programs.

The field fixtures and larger volume schedule are unchanged. Per session
each program has one excluded warmup per phase and 6, 12, 24, 12 and 12
measured blocks respectively. Builds use warm caches, including Go's build
cache. The sessions saw CPU pressure and increased throttle counters.
The first also saw I/O pressure. Compare within blocks. The ranges are
descriptive, with no independent replication or acceptance decision.

ColumnDistance.lean proves the cell translation, recovery after any row
prefix, initialization and conditional arithmetic bounds. It assumes
ordinary distances within the supported range for the bounds and leaves
the machine code outside the proof. The separate replay checks 2,348
individual answers and grouped totals per Metal mode and architecture,
including every length from 0 through 256, high bytes, changing lengths
and all binary strings through length ten. It also checks 257-byte rejection.

Use the same tool versions as above, with metal and metal-cross built at
51971645 and the study files from this revision. Install qemu-aarch64-static
for the Arm64 replay. Use fresh output paths and an available core.

```sh
python3 -m unittest evaluation.diagonal.test_column evaluation.arithmetic.test_arithmetic
nice -n 15 python3 -m evaluation.diagonal.column --cpu 10 --session 1 build/column1.json
nice -n 15 python3 -m evaluation.diagonal.column --cpu 10 --session 2 build/column2.json
```

## Sharing the index between the distance row and the byte string

At [c714789c](https://github.com/ParkerrDev/metal-lang/commit/c714789c5c53c0cd6a20f9cbc8924ec03886a8f1)
we rebuilt both the column version and a version that puts column k+1 at
offset half+k. The right byte is at that same offset. Only the suffix of
a 256-word array needs initialization. Lengths zero and one return their
length before any subtraction. The final cell is at size minus one.

In [Metal](shared/test.kn), loading the right byte into a local just
after the word lets a single successful unsigned range check cover
both reads and the write. The inner loop drops the checked base addition.
The whole file grows by 112 bytes. [C](shared/test.c) and
[Go](shared/test.go) use the same indices and compare the byte directly.
[ColumnDistance](../../proofs/ColumnDistance.lean) relates the indices,
proves the range of the new access and recovers the final column.
Its cell proof still assumes the ordinary distance bounds. The replay
checks both modes and targets with 2,348 individual answers per version,
grouped totals and rejection above 256 bytes.

Each pair gives session one / two. Build, empty launch and single input
are median microseconds per command. Batch columns are median
microseconds per argument including launch. Counts cover the full
formatted file in o200k_base. Both variants use the same compiler.

| Language and index | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Metal column | 277 | 1679 | 243 / 249 | 139 / 140 | 143 / 152 | 1.991 / 1.978 | 1.414 / 1.411 |
| Metal shared | 277 | 1791 | 245 / 247 | 138 / 149 | 141 / 154 | 1.733 / 1.703 | 1.185 / 1.190 |
| C column | 287 | 16160 | 30893 / 30576 | 264 / 283 | 268 / 290 | 1.906 / 1.872 | 0.874 / 0.886 |
| C shared | 281 | 16160 | 30964 / 31564 | 262 / 301 | 268 / 287 | 1.899 / 1.877 | 0.884 / 0.880 |
| Go column | 241 | 2393305 | 90056 / 85737 | 482 / 560 | 484 / 578 | 3.223 / 3.296 | 1.358 / 1.361 |
| Go shared | 239 | 2393305 | 85005 / 84695 | 492 / 529 | 494 / 580 | 3.020 / 3.061 | 1.184 / 1.184 |

Shared indexing took less time than column indexing in all 48 paired
Metal batches. Median paired ratios were 0.870 and 0.858 at 256 inputs,
0.837 and 0.838 at 4,096. The new Metal program beat both C variants
in all 24 blocks at 256 and lost every block to both at 4,096. Against
shared Go at 4,096 it won 11 of 24 with ratios 1.009 and 1.001.
Startup and build differences between Metal versions were inconsistent.
These sessions use the original field tasks and volume schedule above.
Both recorded CPU pressure and rising throttle counters. Repeated
launches on one task cannot establish a general speedup.

The [first](shared/index1.json) and [second](shared/index2.json) archives
retain all six programs, including warmups. The [runner](shared/study.py)
uses the column protocol above. Reproduce with the measured compiler
and toolchains, choosing new destinations and an available core.

```sh
.venv/bin/python -m unittest evaluation.diagonal.test_column evaluation.diagonal.shared.test_index
for session in 1 2; do
  nice -n 15 .venv/bin/python -m evaluation.diagonal.shared.study --cpu 10 --session "$session" "build/index$session.json"
done
```

## Checked index sums

The [paired compiler study](bounded.md) keeps both edit programs fixed
and compares a single unsigned index guard with separate overflow and
range guards on x86-64.

## Bit-parallel distance

[Processing 64 columns at once](stripes/README.md) reduced sustained
time by about 73% against shared indexing in Metal. GCC still led
the matched bit-parallel comparison at 4,096 inputs.
