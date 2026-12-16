# High-word arithmetic on x86-64

Metal Lang now uses a high-word load and one immediate instruction for a bounded sum or product. On 62 scalar map inputs, eight prepared runs and one whole-process run were faster than the previous compiler's output. The remaining comparisons were unresolved. Clang still won 14 prepared cases and GCC won two.

## From source to instructions

The [scalar map task](kernels.kn) looks up two keys per row. A hit holds a zero-extended value and a miss holds the signed value −4294967296. The expression `1+shr(a,32)` therefore gives 1 for a hit and 0 for a miss. The [C program](kernels.c) already has a presence byte to copy. In the Clang process executable the store at 0x1e63 writes the flag and the store at 0x1e6a writes the value. Metal Lang previously used a literal move, a sign-extending high-word load, a checked addition and a conditional overflow branch for each flag.

The [compiler](../../src/task_expr.s) now keeps the [original operand tag](../../src/task_registers.s) when combining expressions. A signed 32-bit constant on the left and a complete frame read shifted right by 32 on the right allow a shorter sequence. The shift can be arithmetic or logical. The check covers the complete saved right operand and the corresponding literal encoding. A different expression, operator or shift count keeps its normal lowering.

In the optimized process image the first flag uses MOVSXD at file offset 0x1089 and LEA at 0x1090. The second uses the same instructions at 0x10fa and 0x1101. The byte range check, bounds check and store remain. Two literal moves and two branches disappear per pair written. The smaller encoding also changes later code addresses. Elapsed time cannot isolate the effects of layout and execution count.

For a product, the same rule uses IMUL with a signed immediate. The [Lean model](../../proofs/DirectMap.lean) bounds the absolute product by 2³¹ × (2³² − 1), below 2⁶³. It also bounds the sum and checks the 8-bit or 32-bit sign extension. These are model proofs. The [differential tests](../../tests/direct_map.py) exercise 2,752 high-word results per profile and target, including signed immediate boundaries, wider arithmetic that must trap and shifts next to 32. The map workload times addition. No multiplication timing gain follows from it.

## Results

Each cell counts lower / unresolved / higher readings for Metal Lang. Prior is the previous Metal Lang compiler. Other covers seven unrelated operations. The [complete CSV](history/high_math/comparisons.csv) includes all timing intervals, duplicate controls and process counter ranges.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 8 / 54 / 0 | 1 / 61 / 0 | 61 / 1 / 0 | 0 / 62 / 0 | 0 / 62 / 0 |
| Map | Slop | Clang | 47 / 1 / 14 | 61 / 1 / 0 | 20 / 1 / 41 | 0 / 62 / 0 | 62 / 0 / 0 |
| Map | Slop | GCC | 57 / 3 / 2 | 62 / 0 / 0 | 22 / 1 / 39 | 0 / 62 / 0 | 62 / 0 / 0 |
| Map | Slop | Rust | 62 / 0 / 0 | 62 / 0 / 0 | 42 / 1 / 19 | 22 / 40 / 0 | 62 / 0 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Slop | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Prepared time improved on changed, hot, repeat, small, tag-last, vary, zero1 and zero32. The two schedule estimates on zero1 were 4.1% and 5.5% lower. Only tag-last improved with launch and I/O included, by 3.2% and 3.0%. None of the 14 other inputs resolved against Prior in either mode.

Clang led on changed, edge-five, edge-four, late-even, late-odd, repeat, tag-break, tag-displaced, tag-first, tag-last, tag-mix, vary, zero1 and zero32 during prepared work. Input 2 remained open. For whole processes tag-mix remained open against Clang. GCC led on tag-break and tag-mix during prepared work, with changed, tag-displaced and tag-last open.

## Costs and limitations

Each scalar image shrank by 24 bytes. The process image went from 12,850 to 12,826 bytes and the prepared image from 13,149 to 13,125 bytes. Cross compiler text grew by 133 bytes. The unchanged batch program uses a separate reply writer. The control builds also compare unoptimized x86-64 and both AArch64 profiles byte for byte in both modes.

User instructions fell on 61 map inputs. The duplicate ranges on sparse did not overlap, leaving that comparison open. Input 64 fell from 39.99 million to 39.73 million instructions. Clang used 69.75 million there. Random keys fell from 11.77 million to 11.51 million, still more than twice Clang's 5.48 million. Even the unrelated inputs include the shorter program's startup work. Building the process image took 368,326 to 368,328 instructions, down from 368,377 to 368,378. Compile time remains unmeasured here.

## Method

The [collector](high_math.py) starts from `b2a90b5` and replaces only `src/task_expr.s` and `src/task_registers.s`. It pins the [programs and tools](history/high_math/programs.json). Both previous scalar images and all six peer images match the [previous comparison](history/map_quads/programs.json). Metal Lang uses `--io --no-solver --target x86_64 --opt`. Clang and GCC compile C17 at `-O3`. Rust uses its locked release profile. The peers differ in representation and allocation. Integration on `9531f44` and `51be72b` reproduced both optimized Metal Lang task images byte for byte. Compiler sizes and build counters describe the isolated change on `b2a90b5`.

One exploratory round on 34 inputs informed the change. Its samples are excluded. The comparison keeps all 62 map inputs and 14 controls. Prepared time includes synchronization, insertion, lookups and reply construction. Process time also includes launch, I/O and exit. Every launch must produce the expected bytes with empty diagnostics and success.

The [raw data](history/high_math/samples.xz) contains 128,896 launches including 12,160 warmups. Each group pairs the candidate and its byte-identical copy with either Prior and Clang or GCC and Rust. Each has two seeded schedules with reversed assignment to equal-length executable names. Each input and mode gets five warmups and all 24 orders twice per schedule. The logs retain the older candidate label `Kern`.

The [replay](writer_results.py) computes geometric means of paired duration ratios. The [estimator](bounded_replay.py) uses the wider endpoints from resampling individual blocks and consecutive groups of six. Each scheme uses 1,094,400 draws for simultaneous 95% intervals across 456 comparisons within each schedule. Both schedules and all order-specific medians must agree on direction. Separation between identical copies in either group leaves all timings for that input and mode unresolved. No correction spans groups, pilots or revisions.

Separate [counter passes](stride_counts.py) cover 1,824 executions and 24 builds each, with four readings in alternating order. User instruction readings require a nonmultiplexed counter. Instructions and minor faults require disjoint ranges and overlapping duplicate readings. Only the [native launcher](../observe/meter.c) supplies peak RSS comparisons.

The memory launcher recorded no major faults. Peak RSS comparisons require overlapping duplicate readings, every reading above the zero control maximum of 1,744 KiB and a gap exceeding twice the maximum calibration error of 1,744 KiB. This is a diagnostic threshold. All 304 duplicate timing comparisons stayed unresolved. A separate pass checked every output digest, order counts and all 1,824 geometric means.

The four timing schedules recorded 398 host observations on logical CPU 10 with AC power and the performance profile. Median system CPU utilization ranged from 7.4% to 11.3% and median RAM use from 36.8% to 38.4%. Every schedule and both counter passes recorded CPU pressure and increasing throttle counters. Three schedules and both counter passes also recorded GPU throttling and I/O pressure. All samples remain in the archive. GPU and process visibility were partial, short processes can escape sampling, energy counters were missing or restricted and no wall power meter was available. Independent replication, energy comparisons and acceptance scoring remain open.

## Reproduction

Use the revision introducing this study, Python and NumPy. Rebuilding requires the recorded tools and offline Cargo dependencies. Set `prior`, `work`, `fresh` and `out` to unused absolute paths on disk. The native comparisons need AArch64 user emulation.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.high_math replay
python3 -m unittest evaluation.micro.test_high_math
mkdir "$prior"
git archive b2a90b5 src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.high_math build --work "$work" --prior "$prior"
python3 -m evaluation.micro.high_math verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_high_math "$work"
python3 tests/direct_map.py
```

For new measurements choose a logical CPU `cpu` and leave another available for sampling. The counter passes require 4 KiB pages and permission to count user instructions. Compiler verification strips debug records containing build paths. Task images must match in full.

```sh
python3 -m evaluation.micro.high_math collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.high_math export --work "$fresh" --archive "$out" --cpu "$cpu"
```
