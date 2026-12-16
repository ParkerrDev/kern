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
