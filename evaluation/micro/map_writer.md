# Map insertion on x86-64

The new Metal Lang writer reduced prepared time on **19 of 49 scalar inputs and 22 of 49 batch inputs** against the previous writer. Scalar input 64 took 10% to 11% less time. The scalar program regressed on edge-eight in both modes. Batch prepared time regressed on 5, chain, late-even and late-odd. Both callers used more instructions on 11 map inputs and all 14 controls.

Both callers finished sooner than Clang, GCC and Rust on every whole-process map comparison here. Prepared time tells a different story. Clang beat scalar Metal Lang on ten inputs including zero1 and zero32. GCC beat it on changed. Clang also beat the batch program on tag-first and tag-last, two new inputs that force collisions with key zero.

## What changed

The [scalar task](kernels.kn) and [batch task](bulk.kn) insert every row with `put32s`, query two keys per row and return a hit byte and a little-endian 32-bit value for each query. Scalar code calls `get32` twice. Batch code uses `get32s`. Each comparison with the previous writer holds the caller source fixed. The [manifest](history/map_writer/programs.json) records the process images and prepared programs. Both previous programs and all six peer binaries match the [strided reader experiment](map_stride.md).

The [C program](kernels.c) stores two 32-bit fields and a presence byte in each 12-byte slot. In the Clang process image, 0x1daf checks presence, 0x1dc0 compares the key and 0x1dc5 and 0x1dc8 advance and mask the index. GCC multiplies the index by 12 at 0x164c, checks presence at 0x1653 and stores the pair and flag at 0x1661 and 0x1665. The [Rust source](../../bench/rust/src/bin/micro.rs) bounds each search by table length. Its executable checks the option tag at 0x19c24, compares the key at 0x19c2b and decrements the probe budget at 0x19c38. The tag and pair stores are at 0x19c46 and 0x19c4c.

Metal Lang uses eight-byte slots. The header stores the position of key zero plus one, or zero when that key is absent. Until the first displacement this tag can only be zero or one. The old insertion loop tested for displacement at 0xc4e after each nonfinal row. The [new writer](../../native/task/runtime.s) tests on entry at 0xc13 and negates the decremented tag at 0xc1c. This gives the smallest key that can match by its low word alone. The distinction matters because an empty slot and a stored pair of zeros have identical bytes.

In the scalar process image the first lane compares the keys at 0xc2b and checks the threshold at 0xc30. A new zero sets the tag and increments the count. A different key can be written directly only to a vacant slot. The store at 0xc35 precedes the next load at 0xc46, so later rows can replace earlier ones. The second lane can reuse the first lane's store for an insertion. Both stores check for the end before another read.

A collision retries the current row with ordered probing. The old loop scanned four slots with a mask at 0xcb5. The new loop reserves eight contiguous slots at 0xcf4 and 0xd58. A short tail goes to scalar code. On full groups, `packssdw` and `pmovmskb` at 0xd47 and 0xd4b produce two bits per slot. A bit scan at 0xd6b and shift at 0xd6f select the earliest equal or zero key for a scalar check. A full table still preserves the successful prefix.

Two exploratory versions promoted scalar locals to registers across map operations. Saving them on each call cost time and a branch on the home-slot comparison slowed mixed hits and misses. Neither version shipped. The scalar caller still spills results at 0xe9e and 0xf51 and uses four separate checked stores. Clang loads both query keys together at 0x1e22.

## Results

Each entry counts lower / unresolved / higher readings for the new Metal Lang program. Metal Lang denotes scalar queries and Batch denotes batch queries. Prior and Earlier are their respective previous builds. Other covers 14 inputs across seven operations. The [complete table](history/map_writer/comparisons.csv) includes duplicate controls, timing intervals, instruction ranges and memory verdicts.

| Inputs | Slop caller | Against | Prepared time | Process time | Instructions | Peak RSS | Minor faults |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Map | Slop | Prior | 19 / 29 / 1 | 16 / 32 / 1 | 38 / 0 / 11 | 0 / 49 / 0 | 0 / 49 / 0 |
| Map | Slop | Clang | 37 / 2 / 10 | 49 / 0 / 0 | 7 / 0 / 42 | 0 / 49 / 0 | 49 / 0 / 0 |
| Map | Slop | GCC | 46 / 2 / 1 | 49 / 0 / 0 | 9 / 0 / 40 | 0 / 49 / 0 | 49 / 0 / 0 |
| Map | Slop | Rust | 49 / 0 / 0 | 49 / 0 / 0 | 29 / 0 / 20 | 18 / 31 / 0 | 49 / 0 / 0 |
| Map | Batch | Earlier | 22 / 23 / 4 | 18 / 31 / 0 | 37 / 1 / 11 | 0 / 49 / 0 | 0 / 49 / 0 |
| Map | Batch | Clang | 45 / 2 / 2 | 49 / 0 / 0 | 34 / 1 / 14 | 0 / 49 / 0 | 48 / 1 / 0 |
| Map | Batch | GCC | 49 / 0 / 0 | 49 / 0 / 0 | 37 / 1 / 11 | 0 / 49 / 0 | 48 / 1 / 0 |
| Map | Batch | Rust | 49 / 0 / 0 | 49 / 0 / 0 | 47 / 1 / 1 | 18 / 31 / 0 | 48 / 1 / 0 |
| Other | Slop | Prior | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Slop | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Slop | Rust | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Earlier | 0 / 14 / 0 | 0 / 14 / 0 | 0 / 0 / 14 | 0 / 14 / 0 | 0 / 14 / 0 |
| Other | Batch | Clang | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | GCC | 14 / 0 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |
| Other | Batch | Rust | 13 / 1 / 0 | 14 / 0 / 0 | 14 / 0 / 0 | 0 / 14 / 0 | 14 / 0 / 0 |

Selected prepared time ratios divide candidate time by comparison time. Brackets give simultaneous intervals within each schedule. A ratio below one favors the candidate.

| Caller | Input | Compared with | First schedule | Second schedule |
| --- | --- | --- | ---: | ---: |
| Slop | zero1 | Prior | 0.962 [0.938, 0.985] | 0.973 [0.944, 1.004] |
| Slop | zero1 | Clang | 1.355 [1.314, 1.405] | 1.363 [1.323, 1.406] |
| Slop | zero32 | Prior | 0.905 [0.883, 0.929] | 0.901 [0.877, 0.929] |
| Slop | zero32 | Clang | 1.339 [1.296, 1.382] | 1.356 [1.312, 1.406] |
| Slop | 64 | Prior | 0.890 [0.871, 0.908] | 0.900 [0.888, 0.915] |
| Slop | 64 | Clang | 0.778 [0.762, 0.792] | 0.779 [0.770, 0.788] |
| Slop | late-even | Prior | 1.012 [0.989, 1.031] | 1.021 [1.002, 1.042] |
| Slop | late-even | Clang | 1.132 [1.108, 1.157] | 1.151 [1.121, 1.180] |
| Slop | tag-first | Prior | 0.985 [0.970, 1.000] | 0.989 [0.967, 1.011] |
| Slop | tag-first | Clang | 1.220 [1.195, 1.244] | 1.216 [1.187, 1.243] |
| Slop | tag-last | Prior | 1.003 [0.981, 1.026] | 1.010 [0.993, 1.036] |
| Slop | tag-last | Clang | 1.273 [1.255, 1.292] | 1.276 [1.244, 1.314] |
| Batch | zero1 | Earlier | 0.929 [0.883, 0.970] | 0.912 [0.883, 0.939] |
| Batch | zero1 | Clang | 0.650 [0.624, 0.678] | 0.639 [0.614, 0.660] |
| Batch | zero32 | Earlier | 0.803 [0.779, 0.827] | 0.830 [0.791, 0.874] |
| Batch | zero32 | Clang | 0.641 [0.623, 0.660] | 0.659 [0.631, 0.696] |
| Batch | 64 | Earlier | 0.936 [0.913, 0.956] | 0.938 [0.919, 0.957] |
| Batch | 64 | Clang | 0.490 [0.483, 0.499] | 0.488 [0.476, 0.502] |
| Batch | late-even | Earlier | 1.026 [1.011, 1.042] | 1.038 [1.019, 1.060] |
| Batch | late-even | Clang | 1.003 [0.989, 1.017] | 1.004 [0.976, 1.029] |
| Batch | tag-first | Earlier | 1.004 [0.981, 1.031] | 1.000 [0.980, 1.021] |
| Batch | tag-first | Clang | 1.061 [1.038, 1.083] | 1.060 [1.036, 1.085] |
| Batch | tag-last | Earlier | 0.925 [0.910, 0.942] | 0.918 [0.898, 0.935] |
| Batch | tag-last | Clang | 1.233 [1.215, 1.255] | 1.229 [1.204, 1.251] |

## Correctness

The [Lean model](../../proofs/DirectMap.lean) adds four proofs covering the threshold, the count adjustment, one accepted direct write and the remaining slot count before an eight-slot load. Machine code remains outside the model. The [native tests](../../tests/maps.c) compare complete tables and headers with scalar insertion, make the input read-only and end both buffers at inaccessible pages. They cover 1,020 layouts per target, varying the starting slot, capacity from 1 to 128, initial runs and strides from 8 to 17 bytes, including full-table failures.

The [collector](map_writer.py) reuses 43 map inputs and 14 controls. Six new map inputs were excluded from exploration. A dictionary implementation must agree with the oracle on every response byte for these inputs.

| Input | Exercise |
| --- | --- |
| tag-first, tag-last | Insert zero before or after a different key with the same home. Replace both repeatedly with zero and nonzero payloads for zero. |
| late-even, late-odd | Cycle through 2,048 homes before the first collision at zero-based row 32,768 or 32,769. The odd case starts after three padding bytes. |
| edge-eight, edge-nine | Start eight or nine slots before the physical end and wrap. Query one live and one absent key sharing that home. |

All 552 [reply checks](test_map_writer.py) passed, covering both sources, both profiles, 63 study inputs and six boundary requests on native x86-64 and emulated AArch64. The compilers integrated with `ea630a6` reproduce the measured x86-64 programs byte for byte. AArch64 output stayed identical in both profiles.

## Timing and controls

The study builds both cross compilers from `9026d35`, applying the [writer patch](history/map_writer/writer.patch) only to the candidate. This isolates the writer from later changes such as word spans. Metal Lang uses `--io --no-solver --target x86_64 --opt`. Clang 23.1.5 and GCC 16.2.1 compile C17 at `-O3`. Rust 1.99.0 uses the locked release profile. Table representation, initialization, allocation and code position differ. Adding writer code moves later parts of the Metal Lang programs. Timing cannot isolate the effects of layout.

After 12 exploratory comparisons on 26 inputs, the programs were fixed for all schedules. Pilot times are excluded. Prepared time includes synchronization, table construction, queries and reply construction. Process time includes launch, I/O and exit. Each launch must return complete expected output, empty diagnostics and success.

Each caller has two groups. One includes its previous version, a byte-identical copy of the candidate and Clang. The other includes a byte-identical copy, GCC and Rust. Each group has two randomized schedules with equal-length executable names and reversed assignments. For every input and mode each schedule starts with five warmup blocks and runs all 24 orders three times. The [raw samples](history/map_writer/samples.xz) cover 310,464 launches including 20,160 warmups. The collector retains the historical `Kern` label for the candidate.

The [replay](writer_results.py) computes geometric means of paired duration ratios with simultaneous 95% intervals over 378 comparisons per schedule. The [estimator](bounded_replay.py) resamples individual blocks and consecutive groups of six with 907,200 draws each and keeps the outer endpoints. Both intervals and both order-specific medians per schedule must agree on direction. A separation between identical copies in either group leaves that caller, mode and input unresolved for every peer. There is no joint correction across groups, pilot selection or revisions. All 504 duplicate comparisons remained unresolved. No timing verdict was vetoed.

## Costs and measurement limits

The optimized scalar process grew from 12,414 to 12,566 bytes and the batch process from 12,710 to 12,862. Prepared executables also grew by 152 bytes each. Plain scalar and batch programs grew by 152 and 148 bytes. The measured cross compiler's text grew by 150 bytes. Compiling the scalar process took 369,444 to 369,446 user instructions versus 369,328 to 369,329 previously. Batch compilation rose from 329,435 to 329,436 instructions to 329,551 to 329,552. These counts do not establish a compile time change.

On all 14 non-map inputs, the minimum process instruction count increased by exactly 76 for each caller. This matches the extra work in the [startup checksum](../../src/native.s). The hardware CRC loop consumes eight bytes in four instructions, so the extra 152 bytes require 19 more iterations even when the program never calls the writer.

The [counter runner](stride_counts.py) made separate passes for user instructions and native `wait4`. Each covered 2,268 complete runs and 48 builds, four readings per command in alternating order. The perf counter must run without multiplexing. Instructions and minor faults require disjoint ranges and overlapping duplicate readings. The scalar process on input 64 dropped from about 70.62 million to 69.07 million instructions. No major faults were recorded.

The timing runner's peak memory can follow its Python parent as seen in the [earlier control](map_pairs.md). Only the [native launcher](../observe/meter.c) supplies resident memory comparisons here. It touches 0, 1, 4 and 16 MiB before and after measurement. A direction requires overlapping duplicates, all readings above the zero control maximum of 1,624 KiB and a gap over twice the largest calibration error of 1,736 KiB. This threshold is diagnostic.

The eight timing captures contain 865 host observations. All ran on logical CPU 10 on AC power with the performance profile. Verification overlapped on CPU 6. Median system CPU utilization by schedule ranged from 8.2% to 17.5% and median RAM use from 36.8% to 39.8%. Every schedule recorded CPU pressure and increasing throttle counters. Five recorded I/O pressure and one memory pressure. Both counter passes also recorded CPU and I/O pressure and throttling. GPU and process visibility were partial, short processes can escape sampling, energy counters were missing or restricted and there was no wall power meter. No schedules were discarded. These are local observations. Independent replication, energy comparisons and acceptance scoring remain open.

## Reproduction

Use the revision introducing this study. Replay needs Python and NumPy. Native output checks additionally need the cross compiler and QEMU user emulation for AArch64.

```sh
export OPENBLAS_NUM_THREADS=1 CARGO_BUILD_JOBS=1
python3 -m evaluation.micro.writer_results
python3 -m unittest evaluation.micro.test_map_writer
make -j1 metallang-cross
python3 -m evaluation.micro.test_map_writer
```

For Linux x86-64 builds use the recorded tools and offline Cargo dependencies. Set `prior`, `snapshot` and `work` to new absolute paths on disk. Compiler comparison strips debug records containing working directories. Task programs must match in full.

```sh
mkdir "$prior" "$snapshot"
git archive 9026d35 src native Makefile | tar -xf - -C "$prior"
mkdir -p "$snapshot/native/task"
cp "$prior/native/task/runtime.s" "$snapshot/native/task/"
patch -d "$snapshot" -p1 < evaluation/micro/history/map_writer/writer.patch
python3 -m evaluation.micro.map_writer "$work" --prior "$prior" --candidate "$snapshot"
python3 -m evaluation.micro.writer_results --verify-build "$work"
```

For new measurements set `fresh` and `out` to unused absolute paths. Choose a logical CPU `cpu` and leave another CPU available for host sampling. The meter requires 4 KiB pages and permission to count user instructions with Linux perf.

```sh
python3 -m evaluation.micro.map_writer "$fresh" --prior "$prior" --candidate "$snapshot" --collect "$cpu"
python3 -m evaluation.micro.writer_results --work "$fresh" --archive "$out" --collect "$cpu"
```
