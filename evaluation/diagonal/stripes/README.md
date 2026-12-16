# Processing 64 columns at once

See [one mask for both updates](seed/README.md) for the follow-up on long inputs.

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

## Byte indices into word tables

Every successful byte read returns 0 through 255. On optimized x86-64,
a word table of at least 256 elements can use that result as an index
without a second bounds check. The [index classifier](../../../src/task_index.s)
requires a whole byte read. Arithmetic on the byte, a smaller table,
or a byte destination keeps its guards. A broader pilot also removed
checks on byte-to-byte lookups. Case-insensitive lgrep slowed in both
pilot sessions, so the published change preserves its image and map.

The [native emitter](../../../src/task_native.s) saves the byte before
evaluating a store's right operand. A call may change the byte source.
The later write still uses the original value. The inner check, call
effects and early failures remain in order. The [proof](../../../proofs/ByteOffset.lean)
models an optional byte, an effect trace and a possibly failing right
operand. The [tests](../../../tests/byte_offset.py) check the instructions,
both integer types, loans, all 256 byte values, three table lengths,
aliasing, transformed indices and trap order.

The compiler grew 112 bytes. The stripe executable shrank from 2,101 to
2,064 bytes. Two reads and one store now access the mask at offsets
0x372, 0x430 and 0x39b. Both compiler versions used the same source as
above. The 453 tokens still exceed shared C's 281 and beat stripe C's
454 by one. The two optimized builds of each of 48 original, 48 compact
and 48 renewed field sources were byte-identical. This optimization
applies to the separate stripe program.

### One stripe and two

The [runner](tables.py) compares 447b0b48 with this change, GCC and
Go. It first repeats the register study's five field phases without
the unrelated driver jobs. It then interleaves six additional batches
using three sets of 40 distinct arguments each. Field and fresh use
the original and renewal fixtures. Both require at most one stripe.
Long uses four alphabets and ten lengths from 130 through 256 bytes.
Every long argument needs two stripes. Each measured block balances
the fixture counts to within one and shuffles their order. Within
each set and size every entry runs in every position twelve times.
Discard the warmup block, leaving 48 measured pairs per comparison
per session. The table covers only those additional batches.

Each cell gives the first / second session median. Time includes launch
in microseconds per input. Ratios use paired elapsed times and favor
the current compiler below one.

| Set | Inputs | Current time | Current / prior | Current / GCC | Current / Go |
|---|---:|---:|---:|---:|---:|
| Field | 256 | 0.829 / 0.824 | 0.991 / 0.993 | 0.633 / 0.625 | 0.341 / 0.328 |
| Fresh | 256 | 0.801 / 0.803 | 0.992 / 0.995 | 0.623 / 0.621 | 0.327 / 0.326 |
| Long | 256 | 1.444 / 1.447 | 0.987 / 0.984 | 0.774 / 0.778 | 0.471 / 0.464 |
| Field | 4,096 | 0.283 / 0.290 | 0.974 / 0.983 | 0.988 / 0.992 | 0.718 / 0.711 |
| Fresh | 4,096 | 0.254 / 0.264 | 0.981 / 0.986 | 0.980 / 0.992 | 0.691 / 0.697 |
| Long | 4,096 | 0.899 / 0.900 | 0.985 / 1.007 | 1.096 / 1.095 | 0.913 / 0.920 |

At 4,096 inputs the new compiler beat prior Metal in 66, 60 and 52
of 96 pairs respectively. Against GCC it won 53, 57 and 4. On the
field set the 17th through 32nd ordered ratios to GCC were 0.964 to
1.013 and 0.970 to 1.017. On long inputs they were 1.078 to 1.104
and 1.077 to 1.122. The shorter sets do not establish a consistent
Metal lead over GCC. GCC led clearly on the long inputs. These are
descriptive ranges for repeated launches of one program. Both sessions
recorded CPU pressure and throttling. The first also recorded GPU
throttling. No independent acceptance run was performed.

The initial five-phase runs recorded current Metal build medians of
0.256 / 0.274 ms, empty launches of 143 / 140 microseconds and
single-input launches of 139 / 138 microseconds. Keep these separate
from the sustained results. [Session one](tables1.json) and
[session two](tables2.json) include every reply, counter and image
hash. Use the same build setup as above, with PRIOR pointing to a
447b0b48 compiler.

```sh
python3 tests/byte_offset.py
python3 -m unittest evaluation.diagonal.stripes.test_tables
python3 -m evaluation.diagonal.stripes.table_summary
for session in 1 2; do
    nice -n 15 python3 -m evaluation.diagonal.stripes.tables --cpu 10 \
        --prior "$PRIOR" --session "$session" "build/tables$session.json"
done
```

## Checking a promoted shift count once

The optimized x86-64 compiler now moves a promoted count directly
into RCX when the entire right operand is one local read. The successful
unsigned check proves the unchanged count is below 64. A second logical
right shift can reuse that fact, as can a subscript into at least 64
elements. A narrower subscript still needs its own check. The existing
index rules discard facts on writes and control-flow joins. The
[arithmetic proof](../../../proofs/ShiftLoops.lean) assumes an unchanged
local. The [compiler tests](../../../tests/shift_registers.py) exercise
the register encodings, map stability, invalidation and trap order.

In the two-stripe loop this removes two push/pop pairs, two moves and
one guard per cell. The executable shrank from 2,064 to 2,044 bytes.
The sources stayed fixed at 453 tokens for Metal, 454 for C and 374
for Go. The shorter shared C program still costs only 281 tokens.

[Session one](shifts1.json) and [session two](shifts2.json) repeat
the byte-table schedule against fe6e6325. Each cell lists the two
session medians. Ratios use paired elapsed times over 48 balanced
blocks per session. Values below one favor the new compiler.

| Set | Inputs | Metal µs/input | vs prior | vs GCC | vs Go |
| --- | ---: | ---: | ---: | ---: | ---: |
| Field | 256 | 0.822 / 0.864 | 1.002 / 0.988 | 0.629 / 0.622 | 0.336 / 0.328 |
| Fresh | 256 | 0.803 / 0.809 | 0.999 / 1.003 | 0.620 / 0.615 | 0.323 / 0.324 |
| Long | 256 | 1.428 / 1.472 | 0.999 / 0.984 | 0.779 / 0.780 | 0.476 / 0.464 |
| Field | 4,096 | 0.283 / 0.292 | 0.993 / 1.005 | 0.987 / 0.999 | 0.714 / 0.712 |
| Fresh | 4,096 | 0.256 / 0.258 | 0.998 / 0.986 | 0.973 / 0.976 | 0.686 / 0.687 |
| Long | 4,096 | 0.894 / 0.911 | 0.990 / 0.995 | 1.097 / 1.091 | 0.905 / 0.900 |

Every 17th to 32nd ordered ratio range against the prior compiler
included one. The size reduction is clear. A runtime gain remains
uncertain. At 4,096 long inputs Metal beat prior Metal in 57 of 96
pairs, GCC in 3 and Go in 91. The ranges against GCC were 1.083 to
1.107 and 1.070 to 1.103. The long-input loss remains open.

The separate initial schedule gave Metal build medians of 0.249 /
0.290 ms, empty launches of 157 / 152 µs and single-input launches of
154 / 161 µs. Both sessions recorded CPU pressure and throttling.
The second also recorded GPU throttling and memory and I/O pressure.
These local measurements cover one program without independent scoring.

Set PRIOR to the fe6e6325 compiler and use the same environment as above.

```sh
python3 tests/shift_registers.py
python3 -m unittest evaluation.diagonal.stripes.test_tables
python3 -m evaluation.diagonal.stripes.table_summary --study shifts
for session in 1 2; do
    nice -n 15 python3 -m evaluation.diagonal.stripes.tables --cpu 10 \
        --prior "$PRIOR" --session "$session" "build/shifts$session.json"
done
```
