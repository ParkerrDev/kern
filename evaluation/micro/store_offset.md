# Checked offsets for narrow stores

The optimized x86-64 scalar program used fewer user instructions on all 62 map inputs. Only edge-four resolved faster than the previous program during prepared work. All 62 whole-process comparisons against the previous program remained unresolved. The result supports a smaller program and lower instruction count. It leaves most timing differences open.

## From source to instructions

The [C program](kernels.c) copies a presence byte and a four-byte value per lookup. Clang writes the value at 0x1e6a in the process executable. The [scalar Metal Lang program](kernels.kn) writes two values at offsets `out+1` and `out+6` when either lookup hits. The previous code loaded each offset base into RAX, added the constant, branched on signed overflow and copied RAX to RCX. After loading the low word of the value, it checked the buffer bound separately.

The [compiler](../../src/task_word.s) now computes the offset in RCX. In the optimized process image the additions are at file offsets 0x10c0 and 0x1125. Each is followed by a four-byte frame read into EAX and a comparison against 4,194,301, the first invalid offset for a four-byte store in a 4 MiB buffer. The byte store between them still checks signed overflow at 0x10ea. Two moves and two overflow branches disappear per written pair. Layout also changes, so a timing difference cannot be attributed solely to the instruction count.

The rule requires an entire frame load plus a nonnegative signed byte and a branch to the task error handler. The complete value must be a masked frame read that cannot fail or perform I/O. [`indexGuard`](../../proofs/Optimized.lean) proves that the unsigned bound rejects every overflowing sum in this range. [`narrowMask`](../../proofs/DirectMap.lean) covers truncation of the value. These models do not verify the emitted machine code. [Tests](../../tests/direct_map.py) check the encoding, negative bases, both valid endpoints, offsets 127 and 128, out-of-bounds writes and the order of visible effects on failure.

## Results

Cells count lower / unresolved / higher readings for Metal Lang. Prior is the previous Metal Lang compiler. Other covers seven unrelated operations. The [full table](history/store_offset/comparisons.csv) retains both schedules, the duplicate controls and the process counter ranges.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 1 / 61 / 0 | 0 / 62 / 0 | 62 / 0 / 0 | 0 / 62 / 0 | 0 / 62 / 0 |
| Map | Slop | Clang | 47 / 3 / 12 | 62 / 0 / 0 | 20 / 0 / 42 | 0 / 62 / 0 | 61 / 1 / 0 |
| Map | Slop | GCC | 56 / 5 / 1 | 61 / 1 / 0 | 23 / 0 / 39 | 0 / 62 / 0 | 61 / 1 / 0 |
| Map | Slop | Rust | 62 / 0 / 0 | 62 / 0 / 0 | 46 / 0 / 16 | 22 / 40 / 0 | 61 / 1 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Slop | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

On edge-four the paired ratios against Prior were 0.964 [0.933, 0.995] and 0.970 [0.942, 0.999]. Clang still won that input, with Metal Lang taking 1.131 and 1.126 times its prepared time. On tag-break the Metal Lang ratios against Prior were 0.981 [0.951, 1.014] and 0.961 [0.931, 0.991]. The first interval includes one, so the comparison stays open. Metal Lang took about 1.43 times Clang's prepared time there.

Clang also led on changed, edge-five, repeat, tag-displaced, tag-first, tag-last, tag-mix, vary, zero1 and zero32. Input 2, late-even and late-odd stayed open. GCC won tag-mix during prepared work, with changed, repeat, tag-break, tag-displaced and tag-last open. Whole-process time against GCC stayed open on input 2. The earlier study's losses that now remain open cannot be counted as wins.

## Costs and limitations

Each scalar program shrank by 20 bytes. The process image went from 12,826 to 12,806 bytes and the prepared image from 13,125 to 13,105 bytes. Cross compiler text grew by 76 bytes. Both optimized batch images matched the previous study. In each mode the scalar images matched Prior on unoptimized x86-64 and both AArch64 profiles.

On tag-break the minimum user instruction count fell from 7,730,683 to 7,468,525. Clang used 4,304,327. On random keys Metal Lang fell from 11.51 million to 11.25 million, still over twice Clang's 5.48 million. The minimum fell by 18 on misses and on each unrelated input. Those cases include startup work, and a pair of misses skips both stores.

Building the prepared program cost 393,879 to 393,881 user instructions, up from 393,870 to 393,871. Building the process program took 368,314 to 368,315, down from 368,326 to 368,328. These small changes in opposite directions do not establish a compile time advantage.

## Method

The [collector](store_offset.py) changes only `src/task_word.s` on `a2d1b4a`. Both Prior images and all six peer images match the [high-word study](history/high_math/programs.json). [Program hashes and tool versions](history/store_offset/programs.json) cover the same task sources and build flags. Metal Lang uses `--io --no-solver --target x86_64 --opt`. Clang and GCC compile C17 at `-O3`. Rust uses the locked release profile. The peers differ in representation and allocation. Integration on `f45b38f` reproduced the optimized Metal Lang programs byte for byte. Compiler costs refer to the isolated change on `a2d1b4a`.

One exploratory round on 34 inputs informed the change. Its samples are excluded. The comparison keeps all 62 map inputs and 14 controls. Prepared time includes synchronization, insertion, lookups and reply construction. Process time also includes launch, I/O and exit. Every launch must produce the expected bytes with empty diagnostics and success.

The [raw data](history/store_offset/samples.xz) contains 128,896 launches including 12,160 warmups. Each group pairs the candidate and its byte-identical copy with either Prior and Clang or GCC and Rust. Each has two seeded schedules with reversed assignment to equal-length executable names. Each input and mode gets five warmups and all 24 orders twice per schedule. The logs retain the older candidate label `Kern`.

The [replay](writer_results.py) computes geometric means of paired duration ratios. The [estimator](bounded_replay.py) uses the wider endpoints from resampling individual blocks and consecutive groups of six. Each scheme uses 1,094,400 draws for simultaneous 95% intervals across 456 comparisons within each schedule. Both schedules and all order-specific medians must agree on direction. Separation between identical copies in either group leaves all timings for that input and mode unresolved. No correction spans groups, pilots or revisions.

Separate [counter passes](stride_counts.py) cover 1,824 executions and 24 builds each, with four readings in alternating order. User instruction readings require a nonmultiplexed counter. Instructions and minor faults require disjoint ranges and overlapping duplicate readings. Only the [native launcher](../observe/meter.c) supplies peak RSS comparisons.

The memory launcher recorded no major faults. Peak RSS requires overlapping duplicate readings, every reading above the zero control maximum of 1,748 KiB and a gap exceeding twice the maximum calibration error of 1,748 KiB. This is a diagnostic threshold. All 304 duplicate timing comparisons stayed unresolved. A separate pass checked all output digests, order counts and 1,824 geometric means.

The timing schedules recorded 497 host observations on logical CPU 10 on AC power with the performance profile. Site checks overlapped. Median system CPU utilization ranged from 15.8% to 35.2% and median RAM use from 46.3% to 48.4%. All four schedules and both counter passes recorded CPU pressure, rising throttle counters, GPU throttling and I/O pressure. All samples are included. GPU and process visibility were partial, short processes can escape sampling, energy counters were missing or restricted and there was no wall power meter. Independent replication, energy comparisons and acceptance scoring remain open.

## Reproduction

Use the revision introducing this study, Python and NumPy. Rebuilding requires the recorded tools and offline Cargo dependencies. Set `prior`, `work`, `fresh` and `out` to unused absolute paths on disk. The native comparisons need AArch64 user emulation.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.store_offset replay
python3 -m unittest evaluation.micro.test_store_offset
mkdir "$prior"
git archive a2d1b4a src native Makefile | tar -C "$prior" -xf -
python3 -m evaluation.micro.store_offset build --work "$work" --prior "$prior"
python3 -m evaluation.micro.store_offset verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_high_math "$work"
python3 tests/direct_map.py
```

For new measurements choose a logical CPU `cpu` and leave another available for sampling. The counter passes require 4 KiB pages and permission to count user instructions. Compiler verification strips debug records containing build paths. Task images must match in full.

```sh
python3 -m evaluation.micro.store_offset collect --work "$fresh" --prior "$prior" --cpu "$cpu"
python3 -m evaluation.micro.store_offset export --work "$fresh" --archive "$out" --cpu "$cpu"
```
