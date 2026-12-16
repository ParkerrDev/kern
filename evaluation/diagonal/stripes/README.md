# Processing 64 columns at once

[Metal](stripe.kn), [C](stripe.c) and [Go](stripe.go) split each argument
in half, compute the byte edit distance between the halves and sum the
answers. The left half rounds down. Inputs longer than 256 bytes fail.
Each implementation adapts the [word-pair algorithm](../../distance/blocks.kn)
to one argument at a time. The [shared-index programs](../shared) are
unchanged controls. All six use the same valid inputs.

## What changed

Each bit represents one column. The mask for a byte identifies every
position where it occurs in the current stripe of the left half.
Two words encode the positive and negative differences between adjacent
cells. A wrapping addition propagates a match across columns. Shifts
move the resulting differences to the next cell. The rightmost valid
bit supplies the next stripe's left boundary, stored in up and down.

Metal initializes those boundary entries on first use and sums the
differences as it goes, restarting the score at the number of columns
processed so far. C and Go initialize both arrays before processing
and sum the final boundary afterward. Zero columns give the length
of the right half. Each stripe builds fresh masks. No argument can
reuse another argument's boundary values.

[Lean](../../../proofs/StripeDistance.lean) checks the local recurrence
for every legal pair of input differences, both equality outcomes and
both sources of the incoming carry. It also checks stripe limits and
recovery of a score from successive differences. Packing the bits into
machine words and the compiler remain outside that proof.

The [executable checks](check.py) use the field matrix recurrence as
an independent oracle. Each of six builds passed 2,426 individual
answers, grouped totals and rejection at 257 bytes. These include
native x86-64 and emulated Arm64 Metal in both modes, GCC and Go.
Cases cover high bytes, every length through 256, and substitutions
around the stripe boundary. The field timing inputs have at most
128 bytes, so only the correctness checks exercise a second stripe.

## Results on df2cdc8c

Each pair gives session one / two. Build is milliseconds per command.
Empty and single are microseconds per command. Batch columns are
microseconds per argument including process launch. Values are medians.
Tokens count the full source with o200k_base. They exclude development
and verification costs.

| Program | Tokens | Bytes | Build | Empty | Single | 256 | 4,096 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Metal shared | 277 | 1791 | 0.294 / 0.291 | 168 / 160 | 168 / 165 | 1.934 / 1.905 | 1.392 / 1.373 |
| Metal stripe | 453 | 2268 | 0.342 / 0.293 | 159 / 163 | 167 / 163 | 0.986 / 0.928 | 0.371 / 0.368 |
| GCC shared | 281 | 16160 | 38.10 / 33.51 | 316 / 306 | 320 / 313 | 2.195 / 2.176 | 1.033 / 1.008 |
| GCC stripe | 454 | 16160 | 56.16 / 47.84 | 323 / 317 | 320 / 316 | 1.498 / 1.471 | 0.338 / 0.320 |
| Go shared | 239 | 2393305 | 108.10 / 94.57 | 621 / 606 | 651 / 624 | 3.796 / 3.699 | 1.436 / 1.382 |
| Go stripe | 374 | 2394565 | 109.19 / 90.90 | 608 / 613 | 651 / 603 | 2.734 / 2.725 | 0.451 / 0.445 |

The Metal stripe program costs 176 more tokens and 477 more executable
bytes than shared Metal. It is one token shorter than matched stripe C
but exceeds the shorter shared C solution by 172 tokens. Keep the
shorter source comparison separate. The faster algorithm does not
establish a task-wide source or build improvement.

Paired Metal stripe / shared Metal median elapsed ratios were 0.494
and 0.485 at 256 inputs, 0.268 and 0.273 at 4,096. Stripe won all
48 pairs. It also beat both matched stripe peers in all 24 pairs at
256 inputs. At 4,096 it beat Go in 23 of 24 pairs with ratios 0.836
and 0.823. It lost to GCC in 23 of 24 pairs with ratios 1.116 and
1.120. The second through eleventh ordered ratios against GCC ran
from 1.033 to 1.282 and 1.039 to 1.439. These are descriptive ranges.
Both sessions recorded CPU pressure and CPU and GPU throttling.
These repeated local runs cover one task. Independent acceptance
remains open.

## Reproduction

Use the field environment with GCC 16.2.1, Go 1.26.11 and tiktoken.
Build Metal and the cross compiler, formatter and frame control.
From the repository root use a free logical CPU and fresh output paths.

```sh
make metal metal-cross build/kernfmt build/kern-frame
python3 -m evaluation.diagonal.stripes.check
python3 -m unittest evaluation.diagonal.stripes.test_stripes
python3 -m evaluation.diagonal.stripes.summary
for session in 1 2; do
    nice -n 15 python3 -m evaluation.diagonal.stripes.study --cpu 10 \
        --session "$session" "build/stripe$session.json"
done
```

The [runner](study.py) schedules six programs in paired blocks using
the field protocol. Exclude block -1 in each phase. Each session
retains six builds, twelve empty launches, 24 single launches, twelve
256-input and twelve 4,096-input launches per program, plus warmups.
[Session one](run1.json) and [session two](run2.json) include hashes,
host risk summaries and every timed answer. The summary command
reads these archives. Raw host observations stay local.

## Keeping indices in all ten promoted registers

The [original source](stripe.kn) places the inner index in RBX. The
compiler at d143dfcf promoted ten locals but recognized only the first
six as direct array indices. Optimized x86-64 now also recognizes RBX,
R12, R13 and R14. The [index code](../../../src/task_index.s) matches
a complete three-byte local read and keeps the old expression tags.
The guard and access use the same register. A successful guard covers
later accesses to equal or larger arrays until the index changes.
Blocks clear all ten facts. The existing single-assignment conditional
can restore entry facts only for the original six slots. Stores keep
their guard after the right operand.

[Proofs](../../../proofs/CheckedChoice.lean) check register selection,
the index whitelist and the wider read. They do not prove the assembly
matcher. [Executable tests](../../../tests/checked_choice.py) cover
all four additional registers, including R12's extended index encoding,
slot recycling, calls, narrower arrays, stale facts and output before
a failing store. In stripe, the two OR instructions at file offsets
0x497 and 0x4a5 read words through RBX. In the original leaderboard
program, the prime sieve checks R14 at 0x7f8 and writes the byte
directly at 0x805. The compiler grew by 24 bytes. Stripe shrank from
2,268 to 2,101, the original five-job executable from 3,199 to 3,174
and the alternative from 5,670 to 5,668.

### Paired results

Both [first](registers1.json) and [second](registers2.json) sessions
use identical Metal sources across compiler versions. Each cell gives
session one / two. Units follow the table above. The runner copies
the stripe sources under new filenames. Compare binaries within this
study since the C and Go artifacts can differ from the earlier runs.

| Stripe | Build ms | Empty µs | Single µs | 256 µs/input | 4,096 µs/input |
|---|---:|---:|---:|---:|---:|
| Prior | 0.275 / 0.264 | 139 / 146 | 141 / 152 | 0.850 / 0.969 | 0.323 / 0.323 |
| Current | 0.249 / 0.256 | 141 / 140 | 146 / 151 | 0.843 / 0.908 | 0.283 / 0.297 |
| GCC | 44.49 / 44.65 | 272 / 276 | 273 / 301 | 1.282 / 1.442 | 0.286 / 0.286 |
| Go | 86.32 / 86.76 | 574 / 543 | 554 / 614 | 2.487 / 2.741 | 0.404 / 0.406 |

At 4,096 inputs current Metal beat prior Metal in 22 of 24 pairs.
Median paired ratios were 0.892 and 0.911. The second through eleventh
ordered values spanned 0.854 to 0.929 and 0.857 to 1.026. Against
GCC it won 10 of 24, with medians 0.994 and 1.038. Against Go it
won 23 of 24 with medians 0.702 and 0.730. At 256 inputs it won 20
of 24 against prior Metal and all 24 against each peer. The small
launch and build comparisons with prior Metal remain unresolved.

The same sessions measured [program](../../leaderboard/program.kn)
and [candidate](../../leaderboard/candidate.kn) separately. Ratios
below divide elapsed time by that source's prior compiler time.
A lower count records how often current Metal finished sooner.

| Job | Program ratio | Lower / 36 | Candidate ratio | Lower / 36 |
|---|---:|---:|---:|---:|
| Startup | 1.029 / 1.021 | 14 | 0.982 / 1.010 | 18 |
| Recurrence | 0.996 / 0.989 | 20 | 1.012 / 0.969 | 18 |
| Euclid | 1.002 / 0.990 | 18 | 0.979 / 1.016 | 16 |
| Prime sieve | 0.685 / 0.686 | 36 | 0.992 / 0.985 | 22 |
| Byte stream | 0.980 / 0.967 | 29 | 1.039 / 0.975 | 18 |

The original prime sieve improved in every pair. Its second through
seventeenth ratios spanned 0.565 to 0.727 and 0.612 to 0.721. The
alternative sieve showed no comparable effect. These runs used CPU
10 at nice 15. Both recorded CPU and I/O pressure and CPU and GPU
throttling. The first also recorded memory pressure. This evidence
does not change the historical leaderboard or establish a general
speedup. Independent acceptance remains open.

Build the previous compiler in a separate d143dfcf export and set
PRIOR to its absolute path. Use the tools listed above. The stripe
schedule now includes eight measured builds per entry and one warmup
per phase. Each driver job gets one warmup and eighteen measured
pairs per session. Both orders occur once per seed. The driver runner
checks all nine streams and expected answers against the archived
fixtures before timing and checks every timed reply.

```sh
python3 tests/checked_choice.py
python3 -m unittest evaluation.diagonal.stripes.test_registers
python3 -m evaluation.diagonal.stripes.register_summary
for session in 1 2; do
    nice -n 15 python3 -m evaluation.diagonal.stripes.registers --cpu 10 \
        --prior "$PRIOR" --session "$session" "build/registers$session.json"
done
```
