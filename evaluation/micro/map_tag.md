# Updating zero keys and checking nearby slots

On 66 scalar and 66 batch map inputs, six scalar cases and nine batch cases improved over their respective baselines in both timing modes. Two batch cases slowed in prepared work. The batch program beat Clang on all four inputs it lost in the [earlier comparison](map_near.md). Clang and GCC both won two new wraparound inputs during prepared work. Broader results and costs follow.

## What changed

Both [scalar](kernels.kn) and [batch](bulk.kn) programs insert all key and value pairs with `put32s`. Scalar code calls `get32` twice per row. Batch code calls `get32s` on both query columns. Each reply uses one byte for presence followed by a four-byte little-endian value. Timing includes insertion and lookup. The batch results therefore measure the combined writer and reader changes.

The [C program](kernels.c) keeps a separate presence flag in each 12-byte slot. In the Clang process image the loop at 0x1e35 checks presence, compares the key at 0x1e40 and wraps the next index at 0x1e48. Metal Lang uses eight-byte slots. Key zero with value zero has the same bits as an empty slot, so the table header records one plus the position of key zero or zero if absent.

The [x86-64 writer](../../native/task/runtime.s) used to search from home on every zero key in the collision loop. A zero key can be at the other end of a long cluster. After committing a row, the writer now uses the cached index directly when the next key is zero and the tag is live. In the batch process image, the move at file offset 0xce2 and sign test lead back to the store at 0xcb1. This replaces only a known key. First insertions still search from home and commit in order.

In a displaced map with a live tag, the batch reader formerly abandoned nearby probes at the first mismatch. It now tries up to two slots for a nonzero key, skipping the tagged slot with wraparound at 0x10a0 and 0x10e4. A matching key gives a hit and a zero low word outside the tag gives a miss. Two occupied mismatches restart the ordinary search for this query and the rest of the batch. The general search caches the end of the current span in R10D at 0x11c5 so a short scalar tail no longer sets up another vector comparison for each mismatch.

[`taggedReplace` and `neighborReply`](../../proofs/DirectMap.lean) prove the replacement and reply properties for a valid table and an ordered probe prefix. They do not verify the machine code. [Guarded tests](../../tests/maps.c) exercise second and third slot hits, full-cycle misses and zero replacements followed by a full-table error. The [native check](test_map_tag.py) compares all reply bytes for both sources on x86-64 and emulated AArch64 with and without optimization.

## Results

Cells count lower / unresolved / higher readings for Metal Lang. Prior and Earlier are the previous scalar and batch programs respectively. Other covers seven unrelated operations. The [comparison table](history/map_tag/comparisons.csv) includes intervals, duplicate outcomes and counter ranges.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 6 / 60 / 0 | 6 / 60 / 0 | 10 / 9 / 47 | 0 / 66 / 0 | 0 / 65 / 1 |
| Map | Slop | Clang | 48 / 3 / 15 | 64 / 2 / 0 | 21 / 0 / 45 | 0 / 66 / 0 | 65 / 1 / 0 |
| Map | Slop | GCC | 61 / 3 / 2 | 65 / 1 / 0 | 24 / 0 / 42 | 0 / 66 / 0 | 65 / 1 / 0 |
| Map | Slop | Rust | 66 / 0 / 0 | 66 / 0 / 0 | 48 / 0 / 18 | 27 / 39 / 0 | 65 / 1 / 0 |
| Map | Batch | Earlier | 9 / 55 / 2 | 9 / 57 / 0 | 16 / 0 / 50 | 0 / 66 / 0 | 0 / 66 / 0 |
| Map | Batch | Clang | 63 / 1 / 2 | 66 / 0 / 0 | 54 / 0 / 12 | 0 / 66 / 0 | 65 / 1 / 0 |
| Map | Batch | GCC | 64 / 0 / 2 | 66 / 0 / 0 | 58 / 0 / 8 | 0 / 66 / 0 | 65 / 1 / 0 |
| Map | Batch | Rust | 66 / 0 / 0 | 66 / 0 / 0 | 64 / 0 / 2 | 27 / 39 / 0 | 65 / 1 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Slop | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 11 / 3 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

The scalar program improved on tag-break, tag-displaced, tag-last, tag-mix, zero-deep and zero-update. The batch program improved on the same six inputs plus edge-eight, edge-four and wrap-tag. Edge-five and edge-nine slowed by about 6% and 7% during prepared work. Neither whole-process regression resolved. Unrelated inputs yielded no clear timing changes against either baseline.

For prepared batch work, Clang won wrap-tag and wrap-far. Zero-update stayed open. GCC won both wrap cases. For scalar work Clang also led on changed, edge-five, edge-four, repeat, tag-break, tag-displaced, tag-first, tag-last, tag-mix, vary, zero-update, zero1 and zero32. GCC led the scalar program on the two wrap cases. The table below gives prepared batch ratios and intervals. Numbers below one favor the new program.

| Batch input | Against | First schedule | Second schedule |
| --- | --- | ---: | ---: |
| tag-break | Earlier | 0.605 [0.582, 0.634] | 0.618 [0.589, 0.653] |
| tag-break | Clang | 0.776 [0.719, 0.838] | 0.784 [0.745, 0.826] |
| tag-displaced | Earlier | 0.690 [0.658, 0.726] | 0.687 [0.651, 0.729] |
| tag-displaced | Clang | 0.802 [0.767, 0.846] | 0.780 [0.746, 0.824] |
| tag-mix | Earlier | 0.664 [0.643, 0.686] | 0.647 [0.627, 0.668] |
| tag-mix | Clang | 0.799 [0.772, 0.826] | 0.770 [0.741, 0.805] |
| edge-four | Earlier | 0.776 [0.753, 0.800] | 0.772 [0.741, 0.800] |
| edge-four | Clang | 0.919 [0.889, 0.951] | 0.925 [0.881, 0.963] |
| edge-five | Earlier | 1.060 [1.020, 1.105] | 1.061 [1.017, 1.109] |
| edge-five | Clang | 0.760 [0.722, 0.790] | 0.771 [0.738, 0.806] |
| edge-nine | Earlier | 1.069 [1.038, 1.102] | 1.073 [1.027, 1.110] |
| edge-nine | Clang | 0.774 [0.755, 0.795] | 0.775 [0.753, 0.798] |
| wrap-tag | Earlier | 0.901 [0.868, 0.939] | 0.899 [0.873, 0.936] |
| wrap-tag | Clang | 1.250 [1.192, 1.292] | 1.241 [1.192, 1.300] |
| wrap-far | Earlier | 0.988 [0.959, 1.022] | 1.003 [0.964, 1.030] |
| wrap-far | Clang | 1.338 [1.294, 1.373] | 1.345 [1.312, 1.376] |

## Costs and limits

The scalar process program grew from 12,806 to 12,814 bytes and the prepared program from 13,105 to 13,113 bytes. Batch programs grew from 13,022 to 13,082 and from 13,321 to 13,381 bytes respectively. Cross compiler text grew by 60 bytes.

On tag-mix, minimum user instruction counts fell from 6,871,270 to 3,956,238 in batch mode. Clang used 4,075,257. On wrap-far the batch count fell only from 8,463,536 to 8,381,665. Clang used 5,005,992. The third nonzero key in that cluster still forces fallback.

On edge-four and edge-eight the first probe leaves three or seven slots and the new scalar tail avoids repeated vector setup. Edge-five and edge-nine instead leave four or eight slots, so the vector comparisons fit exactly. The batch minimum rose by just 34 and 33 instructions on those two cases. These counts do not establish the reason for the timing losses. Code layout and branch locations changed as well.

Many inputs paid a small instruction cost. For example the unrelated 4 KiB byte scan rose from 6,825 to 6,828 instructions in the scalar program and 6,906 to 6,939 in the batch program. The minimum prepared build counts rose by 3 and 12 respectively. These are whole-program counters, including startup. No compile time gain follows. On random keys the scalar program recorded 985 minor faults against 983 to 984 for Prior. Its duplicate ranged from 984 to 986. Treat that small difference cautiously.

## Method

The [collector](map_tag.py) starts at `b4e052a` and changes only `native/task/runtime.s`. The [program and host records](history/map_tag/programs.json) pin both baseline programs in both modes to the [scalar](history/store_offset/programs.json) and [batch](history/map_near/programs.json) archives. All six peer binaries match both studies. Metal Lang uses `--io --no-solver --target x86_64 --opt`, Clang and GCC compile C17 at `-O3`, and Rust uses the locked release profile. The peers differ in representation and allocation. Integration on `3391f16` and `8278049` reproduced all four optimized Metal Lang programs byte for byte. Compiler counts refer to the isolated change on `b4e052a`.

Four exploratory rounds informed the choice of implementation. Starting at home instead of trying adjacent replacements slowed several collision cases. Removing the four-slot comparison hurt edge-five. Pilot samples are excluded. The study retains 62 previous map cases, 14 controls and four additional map inputs chosen before the full run. The new wrap cases begin a cluster at the last slot with zero at slot zero. The update cases displace zero behind one or nine keys and alternate its payload between zero and random words.

Prepared time includes synchronization, insertion, lookup and reply construction. Process time also includes launch, I/O and exit. Every launch must return all expected bytes with empty diagnostics and success. The [logs](history/map_tag/samples.xz) contain 271,360 launches including 25,600 warmups. For each caller one group runs the candidate, its identical copy, its baseline and Clang. The other runs the candidate, its copy, GCC and Rust. Each group has two seeded schedules with reversed assignment to equal-length executable names. Each input and mode gets five warmups and all 24 orders twice per schedule. Raw logs retain the earlier candidate label `Kern`.

The [replay](writer_results.py) computes geometric means of paired ratios. The [estimator](bounded_replay.py) uses the wider endpoints from resampling individual blocks and consecutive groups of six. Each scheme uses 1,152,000 draws for simultaneous 95% intervals across 480 comparisons within each schedule. Both schedules and all order-specific medians must agree on direction. Separation between identical copies in either group leaves all timings for that caller, input and mode unresolved. No correction spans groups, pilots or revisions.

Separate [counter passes](stride_counts.py) each cover 2,880 executions and 48 builds, with four readings in alternating order. User instructions require a nonmultiplexed counter. Instructions and minor faults require disjoint ranges and overlapping duplicate readings. Only the [native launcher](../observe/meter.c) supplies peak RSS comparisons.

The memory launcher recorded no major faults. Peak RSS requires overlapping duplicate readings, every reading above the zero control maximum of 1,624 KiB and a gap exceeding twice the maximum calibration error of 1,688 KiB. This is a diagnostic threshold. All 640 identical-copy timing comparisons stayed unresolved. A separate pass checked all output digests, order counts and 3,840 geometric means.

The eight timing schedules recorded 884 host observations on logical CPU 10 on AC power with the performance profile. Median system CPU utilization ranged from 7.1% to 28.0% and median RAM use from 45.8% to 47.9%. All eight schedules and both counter passes recorded CPU pressure, increasing throttle counters and GPU throttling. Six schedules and the instruction pass recorded I/O pressure. All samples are included. GPU and process visibility were partial, short processes can escape sampling, energy counters were missing or restricted and there was no wall power meter. Independent replication, energy comparisons and acceptance scoring remain open.

## Reproduction

Use the revision introducing this study, Python and NumPy. Rebuilding requires the recorded tools and offline Cargo dependencies. Set `study`, `prior`, `work`, `fresh` and `out` to unused absolute paths on disk. The native comparisons need AArch64 user emulation. The separate word scanner in `8278049` landed after collection. Reverse only that change in a disposable export to reconstruct the measured compiler. The final native checks below use the integrated checkout.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_tag replay
python3 -m unittest evaluation.micro.test_map_tag
mkdir "$prior" "$study"
git archive HEAD | tar -C "$study" -xf -
git diff 8278049^ 8278049 -- native/task/runtime.s | git -C "$study" apply -R
git archive b4e052a src native Makefile | tar -C "$prior" -xf -
(cd "$study" && python3 -m evaluation.micro.map_tag build --work "$work" --prior "$prior")
python3 -m evaluation.micro.map_tag verify --work "$work"
make -j1 slop-cross
python3 -m evaluation.micro.test_map_tag
python3 tests/maps.py
```

For new measurements choose a logical CPU `cpu` and leave another available for sampling. The counter passes require 4 KiB pages and permission to count user instructions. Compiler verification strips debug records containing build paths. Task images must match in full.

```sh
(cd "$study" && python3 -m evaluation.micro.map_tag collect --work "$fresh" --prior "$prior" --cpu "$cpu")
python3 -m evaluation.micro.map_tag export --work "$fresh" --archive "$out" --cpu "$cpu"
```
