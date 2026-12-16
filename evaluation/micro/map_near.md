# Collision probes on x86-64

On tag-first and tag-last, the batch program took **56% and 43% less prepared time than Clang**. Both had previously lost. Batch Metal Lang finished ahead of Clang on 50 of 54 prepared map inputs. Clang won edge-four, tag-break, tag-displaced and tag-mix. Both Metal Lang callers finished ahead of all three peers on every whole-process map input here.

Against the previous compiler, batch prepared time fell on nine inputs and was unresolved on 45. Scalar prepared time improved on five inputs and regressed on four. Both programs grew and used more instructions on most inputs. These are local observations.

## Where the work went

Both [scalar](kernels.kn) and [batch](bulk.kn) programs insert every row with `put32s`. The scalar program calls `get32` twice per row. The batch program calls `get32s` over both query columns. Each answer contains a presence byte and four little-endian value bytes. Timed work includes the inserts, so a change in batch time cannot be attributed to lookup alone.

The [previous comparison](map_writer.md) found Clang ahead of the batch program on tag-first and tag-last. Both alternate lookups of zero and a nonzero key with the same home slot. The [C source](kernels.c) stores a presence flag in each 12-byte slot. In the Clang process executable the load at 0x1e22 fetches both queries. The probe checks presence at 0x1e35, compares keys at 0x1e40 and increments and masks the index at 0x1e45 and 0x1e48. It can distinguish an empty slot from a pair of zeros directly.

Metal Lang already has the information it needs in the header of its eight-byte-slot table. A positive tag is one plus the position of the zero key. In a displaced table the [new reader](../../native/task/runtime.s) loads that tag at file offset 0x1086 in the batch process image. Zero selects its exact slot at 0x10a3. A nonzero key starts at home, skipping the tagged slot if necessary. An equal low word proves a hit. At the first mismatch the ordinary bounded search retries that query from home and finishes the batch, preserving stride and output position. This avoids entering the vector search repeatedly for short predictable probes.

Two other changes address short chains. At the range check, four to seven available slots permit a four-lane comparison. The mask at 0x1134 gives one bit per slot and the first candidate receives the scalar checks. After a failed adjacent replacement check the writer tries one slot past home at 0xcd4. Only a nonzero equal key permits replacement there. All insertions still search from home.

## Results

Each cell counts lower / unresolved / higher values for the candidate. Prior and Earlier are the respective scalar and batch baselines. Other covers seven unrelated operations. The [full table](history/map_near/comparisons.csv) includes duplicate controls, timing intervals and process counter ranges.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 5 / 45 / 4 | 5 / 46 / 3 | 2 / 0 / 52 | 0 / 54 / 0 | 0 / 54 / 0 |
| Map | Slop | Clang | 39 / 2 / 13 | 54 / 0 / 0 | 7 / 0 / 47 | 0 / 54 / 0 | 52 / 2 / 0 |
| Map | Slop | GCC | 48 / 3 / 3 | 54 / 0 / 0 | 9 / 0 / 45 | 0 / 54 / 0 | 52 / 2 / 0 |
| Map | Slop | Rust | 53 / 1 / 0 | 54 / 0 / 0 | 32 / 0 / 22 | 23 / 31 / 0 | 52 / 2 / 0 |
| Map | Batch | Earlier | 9 / 45 / 0 | 8 / 46 / 0 | 8 / 2 / 44 | 0 / 54 / 0 | 0 / 54 / 0 |
| Map | Batch | Clang | 50 / 0 / 4 | 54 / 0 / 0 | 36 / 2 / 16 | 0 / 54 / 0 | 54 / 0 / 0 |
| Map | Batch | GCC | 53 / 1 / 0 | 54 / 0 / 0 | 40 / 2 / 12 | 0 / 54 / 0 | 54 / 0 / 0 |
| Map | Batch | Rust | 54 / 0 / 0 | 54 / 0 / 0 | 50 / 2 / 2 | 23 / 31 / 0 | 54 / 0 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Slop | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 12 / 2 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Scalar prepared time rose by 9% to 10% on 63, 64 and 65 and by 2% to 3% on random. The first three also regressed in whole-process time. The additional replacement test costs four instructions when it misses. On input 64, the minimum whole-process count rose by 261,943, about 0.4%. That difference alone does not explain the timing change. Code placement and branch behavior remain possible contributors. No timing difference against prior builds resolved on the 14 unrelated inputs.

Batch tag-first dropped from 5.53 million to 3.77 million user instructions and tag-last from 6.55 million to 4.33 million. Clang used 4.04 million on both. Batch edge-four rose from 11.20 million to 12.49 million. The four-slot path needs four slots **after** the first mismatch, so edge-four wraps before it can use that path on its first segment.

Selected prepared ratios divide candidate time by peer time. Brackets give simultaneous intervals within each schedule. The full table includes every regression.

| Caller | Input | Compared with | First schedule | Second schedule |
| --- | --- | --- | ---: | ---: |
| Slop | tag-first | Prior | 1.014 [0.996, 1.037] | 0.991 [0.958, 1.025] |
| Slop | tag-first | Clang | 1.224 [1.194, 1.255] | 1.227 [1.178, 1.341] |
| Slop | tag-last | Prior | 1.032 [1.009, 1.053] | 1.025 [0.987, 1.061] |
| Slop | tag-last | Clang | 1.312 [1.283, 1.354] | 1.310 [1.260, 1.350] |
| Slop | tag-break | Prior | 0.991 [0.951, 1.027] | 0.996 [0.971, 1.018] |
| Slop | tag-break | Clang | 1.570 [1.499, 1.619] | 1.569 [1.522, 1.613] |
| Slop | tag-mix | Prior | 1.004 [0.988, 1.020] | 1.010 [0.990, 1.031] |
| Slop | tag-mix | Clang | 1.345 [1.318, 1.374] | 1.356 [1.334, 1.386] |
| Slop | tag-displaced | Prior | 0.996 [0.959, 1.024] | 1.009 [0.985, 1.041] |
| Slop | tag-displaced | Clang | 1.575 [1.525, 1.622] | 1.573 [1.532, 1.625] |
| Slop | late-even | Prior | 0.914 [0.893, 0.935] | 0.915 [0.899, 0.931] |
| Slop | late-even | Clang | 1.033 [1.004, 1.055] | 1.036 [1.013, 1.063] |
| Slop | edge-four | Prior | 0.888 [0.863, 0.919] | 0.876 [0.849, 0.895] |
| Slop | edge-four | Clang | 1.108 [1.074, 1.157] | 1.108 [1.088, 1.128] |
| Slop | edge-eight | Prior | 0.946 [0.927, 0.966] | 0.966 [0.941, 1.025] |
| Slop | edge-eight | Clang | 0.970 [0.954, 0.987] | 0.972 [0.950, 0.994] |
| Batch | tag-first | Earlier | 0.414 [0.402, 0.428] | 0.412 [0.401, 0.426] |
| Batch | tag-first | Clang | 0.440 [0.430, 0.453] | 0.437 [0.419, 0.454] |
| Batch | tag-last | Earlier | 0.467 [0.452, 0.486] | 0.471 [0.460, 0.482] |
| Batch | tag-last | Clang | 0.567 [0.542, 0.594] | 0.567 [0.553, 0.582] |
| Batch | tag-break | Earlier | 0.894 [0.865, 0.920] | 0.903 [0.871, 0.937] |
| Batch | tag-break | Clang | 1.300 [1.269, 1.334] | 1.312 [1.266, 1.356] |
| Batch | tag-mix | Earlier | 0.977 [0.950, 1.004] | 0.971 [0.949, 0.990] |
| Batch | tag-mix | Clang | 1.209 [1.179, 1.238] | 1.203 [1.176, 1.228] |
| Batch | tag-displaced | Earlier | 0.794 [0.775, 0.814] | 0.795 [0.763, 0.828] |
| Batch | tag-displaced | Clang | 1.135 [1.099, 1.168] | 1.147 [1.098, 1.202] |
| Batch | late-even | Earlier | 0.925 [0.907, 0.943] | 0.923 [0.906, 0.941] |
| Batch | late-even | Clang | 0.923 [0.901, 0.944] | 0.925 [0.904, 0.946] |
| Batch | edge-four | Earlier | 1.026 [1.000, 1.055] | 1.032 [0.996, 1.095] |
| Batch | edge-four | Clang | 1.188 [1.147, 1.215] | 1.192 [1.163, 1.229] |
| Batch | edge-eight | Earlier | 0.890 [0.872, 0.907] | 0.883 [0.866, 0.896] |
| Batch | edge-eight | Clang | 0.891 [0.869, 0.910] | 0.885 [0.871, 0.901] |

## Checks and scope

The [model](../../proofs/DirectMap.lean) bounds the predicted index, proves the value of a matching key and checks the signed four-slot threshold. The existing replacement theorem covers a matching nonzero key at any predicted slot. These proofs concern the model. The [guard tests](../../tests/maps.c) exercise real code with the zero tag at the last physical slot, unaligned row gaps and prefilled output. They try a fallback at each position in four rows of widths one through nine, including displaced hits and a full-cycle miss.

The [collector](map_near.py) reuses 49 map inputs and 14 other inputs. Five new cases use 65,535 rows after three padding bytes. Edge-four and edge-five wrap chains through slot zero. Tag-displaced places the zero key behind its home slot with zero payload. Tag-break introduces a displaced hit in the second lane of row 32,768. Tag-mix mixes hits and misses. A separate dictionary must agree with the oracle on every output byte. These five inputs were held out from four exploratory rounds on 24 inputs. The pilots tested 12 variants, including a second scalar probe that slowed long chains. Pilot times are excluded.

## Method and costs

Both compilers start from `1aecb00`. Only the candidate runtime file changes. The [manifest](history/map_near/programs.json) pins the sources, tools and images. Both prior process images match the [checksum experiment](history/checksum.json). The six peer images match the [writer study](history/map_writer/programs.json). Metal Lang uses `--io --no-solver --target x86_64 --opt`. Clang and GCC compile C17 at `-O3`. Rust uses the locked release profile. Layout, initialization and allocation differ among languages.

Prepared timing includes synchronization and reply construction. Whole-process timing includes launch, I/O and exit. Every run requires correct output, empty diagnostics and success. Each caller runs against its prior build, an identical copy and Clang in one group, then against an identical copy, GCC and Rust in another. Each group uses two seeded schedules with equal-length executable names and reversed assignments. Each input and mode gets five warmups followed by all 24 orders twice per schedule. The [raw samples](history/map_near/samples.xz) cover 230,656 launches including 21,760 warmups. The collector retains its historical candidate label `Kern`.

The [replay](writer_results.py) takes geometric means of paired ratios. The [estimator](bounded_replay.py) resamples individual blocks and consecutive groups of six, using 979,200 draws each and the wider endpoints for simultaneous 95% intervals over 408 comparisons per schedule. Both schedules and both order-specific medians in each must agree on direction. A separation between identical copies in either group leaves every timing for that caller, mode and input open. There is no joint correction across groups, pilots or revisions.

All 544 duplicate comparisons remained unresolved. An independent pass over the local logs checked every reply digest, both occurrences of each order and all 3,264 paired geometric means. Both program modes grew by 12 bytes for scalar and 160 for batch. The measured compiler text grew by 159 bytes. Process builds took 368,275 to 368,276 instructions for scalar and 328,388 for batch, up by about 15 and 80 respectively. These counts cannot establish a compile time change. Adding code also increases the work of the startup checksum on unrelated inputs.

The [counter runner](stride_counts.py) measured user instructions and memory separately. Each pass covered 2,448 executions and 48 builds in alternating order. Instruction counts require a nonmultiplexed counter. Both instructions and minor faults require disjoint ranges and overlapping duplicate readings. No major faults occurred. Only the [native launcher](../observe/meter.c) supplies peak RSS comparisons. A direction requires overlapping duplicates, all readings above the zero control maximum of 1,624 KiB and a gap exceeding twice the largest calibration error of 1,688 KiB. This threshold is diagnostic.

The eight schedules recorded 645 host observations on logical CPU 10, on AC with the performance profile. Median CPU utilization ranged from 11.1% to 18.3% and median RAM use from 40.9% to 44.6%. Verification overlapped on CPU 6. Every schedule recorded CPU pressure and increasing throttle counters. One timing schedule and both counter passes also recorded I/O pressure. No schedule was discarded. GPU and process visibility were partial, short jobs can escape sampling, energy counters were missing or restricted and there was no wall power meter. Independent replication, energy comparisons and acceptance scoring remain open.

The signed product rule in `54d1de9` landed during measurement. The combined compiler reproduced all four measured candidate programs byte for byte. The compiler instruction counts above remain specific to the isolated build.

## Reproduction

Use the revision introducing this study, Python with NumPy and the recorded tools. The native output checks also require AArch64 user emulation.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.map_near replay
python3 -m unittest evaluation.micro.test_map_near
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_near
```

Set `prior`, `work`, `fresh` and `out` to unused absolute paths on disk. Rebuilding requires offline Cargo dependencies. Verification compares every program byte and strips debug records from compiler images to remove build paths.

```sh
mkdir "$prior"
git archive 1aecb00 src native Makefile | tar -xf - -C "$prior"
python3 -m evaluation.micro.map_near build --prior "$prior" --work "$work"
python3 -m evaluation.micro.map_near verify --work "$work"
```

For a new measurement choose a logical CPU `cpu` and leave another available for sampling. The counters require 4 KiB pages and permission to count user instructions with Linux perf.

```sh
python3 -m evaluation.micro.map_near collect --prior "$prior" --work "$fresh" --cpu "$cpu"
python3 -m evaluation.micro.map_near export --work "$fresh" --archive "$out" --cpu "$cpu"
```
